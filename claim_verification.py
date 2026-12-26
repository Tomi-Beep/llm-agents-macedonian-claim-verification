import json

from ollama import Client

chat = Client(timeout=600).chat

model = "qwen3:4b-instruct-2507-q4_K_M"
context_tokens = 8192

verdicts = ("поткрепено", "противречи на доказите", "недоволно докази")
answer_fields = {
    "evidence_id": {"type": "string"},
    "verdict": {"type": "string", "enum": list(verdicts)},
    "explanation": {"type": "string"},
}
feedback_fields = {"feedback": {"type": "string"}}


class ModelResponseError(RuntimeError):
    pass


# Every investigator answer uses these same three fields.
answer_instructions = """
Избери еден запис од каталогот и провери го тврдењето според неговиот текст.
Пресудата мора да биде: поткрепено, противречи на доказите, или недоволно докази.
Ако записот не е доволен за проверка, пресудата е недоволно докази.
Објасни ја пресудата во една реченица на македонски и наведи го ID на записот.

Врати JSON во оваа форма:
{
    "evidence_id": "ID на избраниот запис",
    "verdict": "една од трите пресуди",
    "explanation": "објаснување"
}
"""


def ask_model(prompt, fields, stage, *, tokenizer=None, trace=None):
    schema = {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }

    for token_limit in (512, 2048):
        if tokenizer is not None:
            input_tokens = len(tokenizer.encode(prompt).ids)
            # Leave room for Ollama's chat template and the entire response budget.
            if input_tokens + 128 + token_limit > context_tokens:
                raise ModelResponseError(f"{stage}: context budget exceeded ({input_tokens} prompt tokens)")
        response = chat(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            format=schema,
            options={"temperature": 0, "num_predict": token_limit, "num_ctx": context_tokens},
            keep_alive="1m",
        )
        if trace is not None:
            trace.append({"stage": stage, "limit": token_limit, "prompt_tokens": response.prompt_eval_count,
                          "output_tokens": response.eval_count, "done_reason": response.done_reason})
        try:
            answer = json.loads(response.message.content or "")
        except json.JSONDecodeError:
            answer = None

        if response.done_reason != "length" and isinstance(answer, dict):
            valid_fields = True
            for name, field in fields.items():
                value = answer.get(name)
                if field["type"] == "array":
                    valid_fields = valid_fields and isinstance(value, list) and len(value) <= field["maxItems"] and all(
                        isinstance(item, str) and item in field["items"]["enum"] for item in value
                    ) and len(value) == len(set(value))
                else:
                    valid_fields = valid_fields and isinstance(value, str) and bool(value.strip())
            valid_verdict = "verdict" not in fields or answer.get("verdict") in verdicts
            has_citation = "verdict" not in fields or "evidence_ids" not in fields or (
                answer.get("verdict") == "недоволно докази" or bool(answer.get("evidence_ids"))
            )
            if valid_fields and valid_verdict and has_citation:
                return answer

        failure = (
            f"{stage}: incomplete or invalid response "
            f"(done_reason={response.done_reason}, tokens={response.eval_count}/{token_limit})"
        )
        print(failure, flush=True)
        prompt += "\nОдговори кратко и заврши го JSON објектот."

    raise ModelResponseError(failure)


def verify_claim(claim, catalogue, *, shortlist_ids=None, tokenizer=None, trace=None, stage_errors=None):
    fields = answer_fields
    instructions = answer_instructions
    if shortlist_ids is not None:
        fields = {
            "evidence_ids": {"type": "array", "items": {"type": "string", "enum": shortlist_ids}, "maxItems": 3},
            "verdict": answer_fields["verdict"],
            "explanation": answer_fields["explanation"],
        }
        instructions = """
Провери го тврдењето само според дадените записи. Врати JSON со evidence_ids,
verdict и explanation. Пресуди: поткрепено, противречи на доказите, недоволно докази.
Наведувај само ID на записите потребни за пресудата (до три). Ако ниту еден запис
не помага, врати празна листа evidence_ids и пресуда недоволно докази.
Користи повеќе записи ако заедно го решаваат тврдењето. Една реченица објаснување на македонски.
"""

    def ask(prompt, response_fields, stage):
        try:
            if tokenizer is None and trace is None:
                return ask_model(prompt, response_fields, stage)
            return ask_model(prompt, response_fields, stage, tokenizer=tokenizer, trace=trace)
        except ModelResponseError as error:
            if stage_errors is None:
                raise
            stage_errors[stage] = str(error)
            return None

    # One shared first answer: choose evidence AND give a verdict.
    first_prompt = f"""
Тврдење: {claim}

Сите достапни записи со нивните целосни текстови:
{catalogue}

{instructions}
"""
    draft = ask(first_prompt, fields, "draft")
    if draft is None:
        return {}
    print("Прв одговор:", draft, flush=True)

    result = {"draft": draft}

    # Debate: three skeptic comments and three investigator revisions.
    debate_history = "Истражувач:\n" + json.dumps(draft, ensure_ascii=False)

    for round_number in range(1, 4):
        skeptic_prompt = f"""
Ти си скептик кој го проверува најновиот одговор на истражувачот.
Тврдење: {claim}

Сите достапни записи со нивните целосни текстови:
{catalogue}

Досегашна расправа:
{debate_history}

Провери ги изборот на доказ, пресудата и објаснувањето.
Ако друг запис е посоодветен, предложи го неговото ID и објасни зошто.
Ако одговорот е точен, кажи зошто. Не измислувај грешка.
Врати JSON со едно поле "feedback": кратка забелешка на македонски.
"""
        review = ask(skeptic_prompt, feedback_fields, f"skeptic_{round_number}")
        if review is None:
            break
        result[f"skeptic_{round_number}"] = review
        print("Скептик, круг", round_number, ":", review["feedback"], flush=True)
        debate_history += "\nСкептик:\n" + review["feedback"]

        revision_prompt = f"""
Ти си истражувачот. Провери го својот најнов одговор.
Тврдење: {claim}

Сите достапни записи со нивните целосни текстови:
{catalogue}

Досегашна расправа:
{debate_history}

Можеш да избереш друг запис и да ги смениш пресудата и објаснувањето.
Прифати ја забелешката на скептикот само ако е оправдана со доказите.
{instructions}
"""
        answer = ask(revision_prompt, fields, f"debate_{round_number}")
        if answer is None:
            break
        print("Дебата, круг", round_number, ":", answer, flush=True)
        debate_history += "\nИстражувач:\n" + json.dumps(answer, ensure_ascii=False)
        result[f"debate_{round_number}"] = answer

    # A separate path: restart from the draft, without the debate.
    self_history = "Прв одговор:\n" + json.dumps(draft, ensure_ascii=False)

    for revision_number in range(1, 7):
        self_prompt = f"""
Ти си истражувачот. Повторно провери го својот најнов одговор.
Тврдење: {claim}

Сите достапни записи со нивните целосни текстови:
{catalogue}

Твои претходни одговори:
{self_history}

Провери ги изборот на доказ, пресудата и објаснувањето.
Можеш да избереш друг запис. Поправи ги грешките или задржи го точниот одговор.
{instructions}
"""
        answer = ask(self_prompt, fields, f"self_revision_{revision_number}")
        if answer is None:
            break
        print("Самостојна ревизија", revision_number, ":", answer, flush=True)
        self_history += "\nСледен одговор:\n" + json.dumps(answer, ensure_ascii=False)
        result[f"self_revision_{revision_number}"] = answer

    return result

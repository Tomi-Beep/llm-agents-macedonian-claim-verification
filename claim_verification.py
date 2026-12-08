import json

from ollama import chat

model = "qwen3:4b-instruct-2507-q4_K_M"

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


def ask_model(prompt, fields, stage):
    schema = {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }

    for token_limit in (512, 2048):
        response = chat(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            format=schema,
            options={"temperature": 0, "num_predict": token_limit, "num_ctx": 8192},
            keep_alive="1m",
        )
        try:
            answer = json.loads(response.message.content or "")
        except json.JSONDecodeError:
            answer = None

        if response.done_reason != "length" and isinstance(answer, dict):
            has_required_text = all(
                isinstance(answer.get(field), str) and answer[field].strip() for field in fields
            )
            if has_required_text and ("verdict" not in fields or answer["verdict"] in verdicts):
                return answer

        failure = (
            f"{stage}: incomplete or invalid response "
            f"(done_reason={response.done_reason}, tokens={response.eval_count}/{token_limit})"
        )
        print(failure, flush=True)
        prompt += "\nОдговори кратко и заврши го JSON објектот."

    raise ModelResponseError(failure)


def verify_claim(claim, catalogue):
    # One shared first answer: choose evidence AND give a verdict.
    first_prompt = f"""
Тврдење: {claim}

Сите достапни записи со нивните целосни текстови:
{catalogue}

{answer_instructions}
"""
    draft = ask_model(first_prompt, answer_fields, "draft")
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
        review = ask_model(skeptic_prompt, feedback_fields, f"skeptic_{round_number}")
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
{answer_instructions}
"""
        answer = ask_model(revision_prompt, answer_fields, f"debate_{round_number}")
        print("Дебата, круг", round_number, ":", answer, flush=True)
        debate_history += "\nИстражувач:\n" + json.dumps(answer, ensure_ascii=False)
        result[f"skeptic_{round_number}"] = review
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
{answer_instructions}
"""
        answer = ask_model(self_prompt, answer_fields, f"self_revision_{revision_number}")
        print("Самостојна ревизија", revision_number, ":", answer, flush=True)
        self_history += "\nСледен одговор:\n" + json.dumps(answer, ensure_ascii=False)
        result[f"self_revision_{revision_number}"] = answer

    return result

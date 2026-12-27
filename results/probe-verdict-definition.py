
"""Probe the missing-observation instruction on one Eurostat development family.

From the repository root with Ollama running and the default model installed:
    python results/probe-verdict-definition.py results/verdict-definition-probe.json

Each case has one first answer from the original prompt. Both conditions
recheck that answer once with the same source passage and output schema.
The experimental condition adds one instruction in Macedonian. This probe
does not run the debate branch or the full test retrieval pipeline.
"""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import random
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claim_verification as workflow
from collection_retrieval import passage

DEFINITION = (
    "Недоволно докази: ако недостига година или вредност потребна за проверка на тврдењето, "
    "избери „недоволно докази“ дури и кога некој запис ја опфаќа соодветната тема."
)
SEED = 271226
PHASE = "development-check"


def development_family():
    with ZipFile("data/evaluation-split/final-audited-collection.zip") as archive:
        evidence = {r["id"]: r for r in json.loads(archive.read("evidence.json"))}
        batches = json.loads(archive.read(f"{PHASE}/batches.json"))
        groups = {}
        for batch in batches:
            if "eurostat" not in batch:
                continue
            for row in json.loads(archive.read(f"{PHASE}/{batch}.json")):
                case = row["case"]
                anchor, = case["evidence_ids"]
                groups.setdefault(anchor, {})[row["reference"]["verdict"]] = case
    keys = sorted(anchor for anchor, cases in groups.items() if set(cases) == set(workflow.verdicts))
    anchor = random.Random(SEED).choice(keys)
    return evidence[anchor], groups[anchor]


def revision(case, evidence, definition, first_answer):
    run_model = workflow.ask_model

    def ask(prompt, fields, stage, **options):
        if stage == "draft" and first_answer is not None:
            return first_answer
        if stage not in {"draft", "self_revision_1"}:
            raise workflow.ModelResponseError("Stage outside the one-revision probe")
        if definition:
            prompt += f"\n{definition}\n"
        return run_model(prompt, fields, stage, **options)

    trace = []
    try:
        workflow.ask_model = ask
        with redirect_stdout(io.StringIO()):
            answers = workflow.verify_claim(
                case["claim"], passage(evidence), shortlist_ids=[evidence["id"]],
                trace=trace, stage_errors={},
            )
    finally:
        workflow.ask_model = run_model
    return answers["draft"], {"answer": answers.get("self_revision_1"), "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    evidence, cases = development_family()
    result = {
        "phase": PHASE, "seed": SEED, "passage_id": evidence["id"], "guidance": DEFINITION,
        "model": workflow.model, "cases": [],
    }
    for verdict in reversed(workflow.verdicts):
        case = cases[verdict]
        row = {"id": case["id"], "claim": case["claim"], "reference": verdict, "conditions": {}}
        result["cases"].append(row)
        first_answer = None
        for name, instruction in (("original", ""), ("definition", DEFINITION)):
            first_answer, output = revision(case, evidence, instruction, first_answer)
            row["first_answer"] = first_answer
            row["conditions"][name] = output
            pending = args.output.with_suffix(".tmp")
            pending.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            pending.replace(args.output)
            print(case["id"], name, (output["answer"] or {}).get("verdict"), flush=True)


if __name__ == "__main__":
    main()


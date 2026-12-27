import argparse
import json
from pathlib import Path

from claim_verification import ModelResponseError, model, verify_claim

parser = argparse.ArgumentParser(description="Run the Macedonian claim verification benchmark.")
parser.add_argument("--dataset", type=Path, default=Path("data/pilot-v1.json"))
parser.add_argument("--output", type=Path, default=Path("results/pilot-results.json"))
parser.add_argument("--limit", type=int)
parser.add_argument("--case-id", action="append", help="Run a specific case. Repeat to run several.")
parser.add_argument("--model", default=model, help="Ollama model tag (default: %(default)s).")
args = parser.parse_args()

# Run this script from the project folder.
with args.dataset.open(encoding="utf-8") as file:
    dataset = json.load(file)

# The model sees every evidence ID, title and full passage.
catalogue = ""
for record in dataset["evidence"]:
    catalogue += f"ID: {record['id']}\n"
    catalogue += f"Наслов: {record['title']}\n"
    catalogue += f"Текст: {record['text']}\n\n"

cases = dataset["cases"]
if args.case_id:
    cases = [case for case in cases if case["id"] in args.case_id]
cases = cases[:args.limit]
if not cases:
    parser.error("no cases match the requested dataset and filters")

stages = [
    "draft",
    "debate_1", "debate_2", "debate_3",
    "self_revision_1", "self_revision_2", "self_revision_3",
    "self_revision_4", "self_revision_5", "self_revision_6",
]

selection_counts = {}
verdict_counts = {}
for stage in stages:
    selection_counts[stage] = 0
    verdict_counts[stage] = 0

results = []
failures = 0
args.output.parent.mkdir(parents=True, exist_ok=True)

for case in cases:
    print("\nСлучај:", case["id"], flush=True)
    print("Тврдење:", case["claim"], flush=True)

    # The reference verdict and evidence IDs are used only for scoring.
    try:
        result = verify_claim(case["claim"], catalogue, model_name=args.model)
    except ModelResponseError as error:
        result = {"failure": str(error)}
        failures += 1
    else:
        for stage in stages:
            answer = result[stage]
            answer["selection_correct"] = answer["evidence_id"] in case["evidence_ids"]
            answer["verdict_correct"] = answer["verdict"] == case["verdict"]

            if answer["selection_correct"]:
                selection_counts[stage] += 1
            if answer["verdict_correct"]:
                verdict_counts[stage] += 1

    result["case"] = case
    result["model"] = args.model
    results.append(result)

    # Write a temporary file so interruption leaves the previous results readable.
    pending = args.output.with_suffix(args.output.suffix + ".tmp")
    with pending.open("w", encoding="utf-8") as file:
        json.dump(results, file, ensure_ascii=False, indent=2)
    pending.replace(args.output)

scored = len(results) - failures
print(f"Scored {scored}/{len(results)} cases. Response failures: {failures}.", flush=True)
for stage in stages:
    print(f"{stage}: evidence {selection_counts[stage]}/{scored}, verdict {verdict_counts[stage]}/{scored}")

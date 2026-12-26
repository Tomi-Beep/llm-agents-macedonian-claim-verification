"""Recalculate the original and audited scores from the two saved cluster jobs."""

import csv
import json
import sys
from pathlib import Path


folder = Path("archive/final-cluster-results/results")
if len(sys.argv) > 1:
    folder = Path(sys.argv[1])

stages = [
    "draft", "debate_1", "debate_2", "debate_3",
    "self_revision_1", "self_revision_2", "self_revision_3",
    "self_revision_4", "self_revision_5", "self_revision_6",
]
final_stages = ["draft", "debate_3", "self_revision_6"]

# Each list is one additional sufficient proof. The permit counts must be cited together.
alternatives = {
    "eu-tour-occ-arnat-056-3": ["eu-tour-occ-arnat-032"],  # Hotel arrivals exceed the claimed total.
    "ms-23-002-1": ["ms-23-034"],  # All waste is less than the claimed non-hazardous waste.
    "ms-10-017-2": ["ms-10-021", "ms-10-033"],  # Both types of investor.
    "ms-02-014-2": ["ms-02-057"],  # 2022 at 2021 prices.
    "ms-02-026-3": ["ms-02-059"],
    "ms-02-050-1": ["ms-02-054"],
    "ms-02-058-2": ["ms-02-037"],  # Current prices in the reference year itself.
}


def evidence_match(citations, evidence_sets, exact=False):
    if not evidence_sets:
        return None  # Insufficient evidence has no required citations.

    cited = set(citations)
    for group in evidence_sets:
        required = set(group)
        if exact and cited == required:
            return True
        if not exact and required.issubset(cited):
            return True
    return False


def missing_context(case):
    claim = case["claim"]
    if case["id"].startswith("ms-22-"):
        return True  # Survey quarter and denominator.
    if case["id"].startswith("ms-21-") and "квадратни метри" in claim:
        return True  # Area unit.
    if case["id"].startswith("ms-06-") and "тонски километри" in claim:
        return True  # Pipeline cargo.
    return False


rows = {}
configuration = None
for part in [1, 2]:
    directory = folder / f"held-out-top31-part{part}"
    for path in sorted(directory.glob("*.json")):
        batch = json.loads(path.read_bytes())
        run = batch["configuration"]
        settings = run.copy()
        del settings["case_ids"]
        if configuration is None:
            configuration = settings
        if settings != configuration or run["phase"] != "held-out":
            raise ValueError(f"Mixed experiments in {path}")
        if run["input_sha256"] != "c24396ad9b5f118fed95b78c071cb5bb1995145663609706431657a42c7387a7":
            raise ValueError(f"Unexpected test collection in {path}")
        for row in batch["rows"]:
            case_id = row["case"]["id"]
            if case_id in rows:
                raise ValueError(f"Duplicate claim {case_id}")
            rows[case_id] = row

if len(rows) != 8220:
    raise ValueError(f"Expected 8220 claims, found {len(rows)} in {folder}")

results = []
for case_id, row in rows.items():
    reference = row["reference"]
    verdict = reference["verdict"]
    original_sets = reference["evidence_sets"]
    audited_sets = original_sets.copy()
    if case_id in alternatives:
        audited_sets.append(alternatives[case_id])

    answers = row.get("answers", {})
    paired = all(stage in answers for stage in final_stages)
    ambiguous = reference["full_collection_status"] == "potential-alternative-evidence"
    primary = paired and not ambiguous
    answerable = bool(original_sets)
    context_flag = answerable and missing_context(row["case"])

    for stage in stages:
        if stage not in answers:
            continue
        answer = answers[stage]
        citations = answer["evidence_ids"]
        correct_verdict = answer["verdict"] == verdict
        original_evidence = evidence_match(citations, original_sets)
        audited_evidence = evidence_match(citations, audited_sets)
        exact_evidence = evidence_match(citations, audited_sets, exact=True)

        # Claims with insufficient evidence need only the right verdict.
        original = correct_verdict and (not answerable or original_evidence)
        audited = correct_verdict and (not answerable or audited_evidence)
        exact = correct_verdict and (not answerable or exact_evidence)

        saved = row["scores"][stage]
        old_score = saved["joint_match"] if answerable else saved["verdict_match"]
        if original != old_score or original_evidence != saved["evidence_match"] or correct_verdict != saved["verdict_match"]:
            raise ValueError(f"Original score mismatch for {case_id} at {stage}")

        results.append({
            "case_id": case_id, "stage": stage, "primary": primary, "paired": paired,
            "answerable": answerable, "context_flag": context_flag,
            "reference": verdict, "prediction": answer["verdict"],
            "citations": "|".join(citations), "verdict_match": correct_verdict,
            "original_evidence": original_evidence, "audited_evidence": audited_evidence,
            "original": original, "audited": audited, "exact": exact,
        })


def summarize(group):
    totals = {}
    for stage in stages:
        metrics = ["verdict_match", "original_evidence", "audited_evidence", "original", "audited", "exact"]
        counts = dict.fromkeys(metrics, 0)
        counts["available"] = 0
        for result in group:
            if result["stage"] == stage:
                counts["available"] += 1
                for rule in metrics:
                    if result[rule]:
                        counts[rule] += 1
        totals[stage] = counts
    return totals


primary = [r for r in results if r["primary"]]
summary = {"configuration": configuration, "attempted": len(rows), "saved_answers": len(results),
           "alternative_proofs": alternatives}
groups = {
    "primary": primary,
    "answerable": [r for r in primary if r["answerable"]],
    "insufficient": [r for r in primary if not r["answerable"]],
    "without_context_flags": [r for r in primary if not r["context_flag"]],
    "all_paired": [r for r in results if r["paired"]],
    "all_attempts": results,
}
for name, group in groups.items():
    summary[name] = summarize(group)

output = Path(__file__).parent / "results/held-out-rescoring.json"
output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
with (folder.parent / "rescored-answers.csv").open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(results[0]))
    writer.writeheader()
    writer.writerows(results)

print(f"Rescored {len(results):,} answers. Saved counts in {output}.")
for stage in final_stages:
    print(stage, summary["primary"][stage])

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile


parser = argparse.ArgumentParser(description="Summarize collection results without mixing audited and provisional labels.")
parser.add_argument("directory", type=Path, nargs="+")
parser.add_argument("--expected-archive", type=Path, help="Require every held-out claim exactly once")
args = parser.parse_args()

groups = defaultdict(list)
seen = set()
configuration = None
expected = set()
for path in sorted(path for directory in args.directory for path in directory.glob("*.json")):
    result = json.loads(path.read_bytes())
    run = result["configuration"]
    settings = {name: value for name, value in run.items() if name != "case_ids"}
    if configuration is None:
        configuration = settings
    if settings != configuration or expected.intersection(run["case_ids"]):
        raise SystemExit(f"Mixed configurations or overlapping batches at {path}")
    expected.update(run["case_ids"])
    saved_ids = [row["case"]["id"] for row in result["rows"]]
    saved_id_set = set(saved_ids)
    if saved_ids != [case_id for case_id in run["case_ids"] if case_id in saved_id_set]:
        raise SystemExit(f"Unexpected or duplicate case in {path}")
    for row in result["rows"]:
        seen.add(row["case"]["id"])
        groups[row["reference"]["status"]].append(row)

if not seen:
    raise SystemExit("No completed attempts found")
if args.expected_archive:
    if configuration.get("input_sha256") != hashlib.sha256(args.expected_archive.read_bytes()).hexdigest():
        raise SystemExit("Final results use a different frozen collection")
    with ZipFile(args.expected_archive) as archive:
        batches = json.loads(archive.read("held-out/batches.json"))
        required = {item["case"]["id"] for batch in batches
                    for item in json.loads(archive.read(f"held-out/{batch}.json"))}
    if expected != required or seen != required:
        raise SystemExit(f"Incomplete final test: {len(seen & required)}/{len(required)} expected cases")

stages = ("draft", "debate_1", "debate_2", "debate_3", *(f"self_revision_{i}" for i in range(1, 7)))


def failed_stages(row):
    errors = set(row.get("stage_errors", {}))
    # Older result files stored only one error message for the entire claim.
    if "verification_error" in row:
        errors.add(row["verification_error"].split(":", 1)[0])
    return {stage.replace("skeptic_", "debate_") for stage in errors}


output = {"attempted": len(seen), "pending_in_saved_batches": len(expected - seen), "groups": {}}
for status, rows in sorted(groups.items()):
    completed = [r for r in rows if all(stage in r.get("scores", {}) for stage in stages)]
    info = {"attempted": len(rows), "scored": len(completed),
            "errors": Counter("search" if "search_error" in r else "verification" for r in rows
                              if "search_error" in r or "verification_error" in r or r.get("stage_errors"))}
    info["workers"] = Counter(r.get("workers", 1) for r in rows)
    info["paths"] = {}
    for name, final_stage, path_stages in (("draft", "draft", stages[:1]),
                                          ("debate", "debate_3", stages[1:4]),
                                          ("self_revision", "self_revision_6", stages[4:])):
        scored = sum(final_stage in r.get("scores", {}) for r in rows)
        failed = sum(bool(failed_stages(r).intersection(path_stages)) for r in rows)
        info["paths"][name] = {"scored": scored, "failed": failed, "unscored": len(rows) - scored - failed}
    with_gold = [r for r in rows if r["reference"]["evidence_sets"]]
    shortlisted = [r for r in with_gold if r.get("retrieval", {}).get(str(configuration["k"]), {}).get("prompt_hit")]
    provided = []
    for r in with_gold:
        ids = r.get("verification_shortlist", r.get("retrieval", {}).get(str(configuration["k"]), {}).get("ids", []))
        if any(set(group) <= set(ids) for group in r["reference"]["evidence_sets"]):
            provided.append(r)
    if with_gold:
        info["evidence_retrieval"] = {
            "eligible": len(with_gold),
            "sufficient_shortlist": len(shortlisted),
            "missed_shortlist": sum("retrieval" in r for r in with_gold) - len(shortlisted),
            "reference_evidence_added_cases": sum(bool(r.get("reference_evidence_added")) for r in with_gold),
            "verification_shortlist_sufficient": len(provided),
        }
    info["stages"] = {}
    for stage in stages:
        outcomes = [r["scores"][stage] for r in rows if stage in r.get("scores", {})]
        failed = sum(stage in failed_stages(r) for r in rows)
        info["stages"][stage] = {"scored": len(outcomes), "failed": failed,
                                 "unscored": len(rows) - len(outcomes) - failed,
                                 "reference_verdict_matches": sum(o["verdict_match"] for o in outcomes)}
        if with_gold:
            info["stages"][stage].update({"evidence_matches": sum(bool(o.get("evidence_match")) for o in outcomes),
                                          "evidence_matches_when_shortlisted": sum(
                                              bool(r.get("scores", {}).get(stage, {}).get("evidence_match")) for r in provided
                                          ),
                                          "joint_matches": sum(bool(o.get("joint_match")) for o in outcomes)})
    paired_stages = ("draft", "debate_3", "self_revision_6")
    paired = [r for r in rows if all(stage in r.get("scores", {}) for stage in paired_stages)]
    paired_gold = [r["scores"] for r in paired if r["reference"]["evidence_sets"]]
    info["paired_final"] = {"scored": len(paired), "evidence_eligible": len(paired_gold), "stages": {}}
    for stage in paired_stages:
        outcomes = [r["scores"][stage] for r in paired]
        counts = {"reference_verdict_matches": sum(o["verdict_match"] for o in outcomes)}
        if with_gold:
            counts["evidence_matches"] = sum(bool(o["evidence_match"]) for o in outcomes)
            counts["joint_matches"] = sum(bool(o["joint_match"]) for o in outcomes)
            if stage != "draft":
                counts["joint_corrections_from_draft"] = sum(
                    not scores["draft"]["joint_match"] and scores[stage]["joint_match"] for scores in paired_gold
                )
                counts["joint_regressions_from_draft"] = sum(
                    scores["draft"]["joint_match"] and not scores[stage]["joint_match"] for scores in paired_gold
                )
        info["paired_final"]["stages"][stage] = counts
    output["groups"][status] = info

if configuration.get("phase") == "held-out":
    final_rows = [row for rows in groups.values() for row in rows]
    validated = {"verified-with-sufficient-evidence", "verified-insufficient-in-shortlist",
                 "verified-insufficient-reported-observations"}
    if not set(groups) <= validated:
        raise SystemExit("Held-out scores require validated shortlist references")

    def verification_correct(score):
        return score["verdict_match"] if score["joint_match"] is None else score["joint_match"]

    output["overall"] = {"attempted": len(final_rows), "known_development_overlap": sum(
        bool(row["reference"].get("development_overlap")) for row in final_rows), "stages": {}}
    output["overall"]["full_collection_ambiguous"] = sum(
        row["reference"].get("full_collection_status") == "potential-alternative-evidence" for row in final_rows
    )
    for stage in stages:
        outcomes = [row["scores"][stage] for row in final_rows if stage in row.get("scores", {})]
        output["overall"]["stages"][stage] = {
            "scored": len(outcomes),
            "reference_verdict_matches": sum(score["verdict_match"] for score in outcomes),
            "verification_matches": sum(verification_correct(score) for score in outcomes),
        }
    paired_stages = ("draft", "debate_3", "self_revision_6")
    paired = [row for row in final_rows if all(stage in row.get("scores", {}) for stage in paired_stages)]
    for name, comparison in (("paired_final", paired), ("paired_without_known_development_overlap", [
        row for row in paired if not row["reference"].get("development_overlap")
    ]), ("paired_without_full_collection_ambiguity", [
        row for row in paired if row["reference"].get("full_collection_status") != "potential-alternative-evidence"
    ])):
        output["overall"][name] = {"scored": len(comparison), "stages": {}}
        for stage in paired_stages:
            outcomes = [row["scores"][stage] for row in comparison]
            stage_counts = {
                "reference_verdict_matches": sum(score["verdict_match"] for score in outcomes),
                "verification_matches": sum(verification_correct(score) for score in outcomes),
            }
            if stage != "draft":
                stage_counts["corrections_from_draft"] = sum(
                    not verification_correct(row["scores"]["draft"]) and verification_correct(row["scores"][stage])
                    for row in comparison
                )
                stage_counts["regressions_from_draft"] = sum(
                    verification_correct(row["scores"]["draft"]) and not verification_correct(row["scores"][stage])
                    for row in comparison
                )
            output["overall"][name]["stages"][stage] = stage_counts
print(json.dumps(output, indent=2))

import json
from pathlib import Path
from zipfile import ZipFile


folder = Path(__file__).resolve().parent
data = folder.parents[1] / "data"
stages = ["draft", "debate_1", "debate_2", "debate_3"]
stages += [f"self_revision_{n}" for n in range(1, 7)]

groups = {"MAKSTAT": [], "Eurostat": [], "Pilot": []}
provenance = {}

for name, group in [
    ("makstat-batch-001", "MAKSTAT"),
    ("makstat-batch-002", "MAKSTAT"),
    ("eurostat-batch-001", "Eurostat"),
    ("eurostat-batch-002", "Eurostat"),
    ("pilot-part-1", "Pilot"),
    ("pilot-part-2", "Pilot"),
]:
    sources = []
    if group == "Pilot":
        pilot = json.loads((data / "pilot-v1.json").read_bytes())["cases"]
        cases = pilot[:15] if name.endswith("1") else pilot[15:]
    else:
        batch = "batch-" + name.rsplit("-", 1)[1]
        with ZipFile(data / group.lower() / "batches.zip") as archive:
            cases = json.loads(archive.read(f"{batch}/data/pilot-v1.json"))["cases"]
        sources.append(("379384251", folder.parent / "kaggle-v3" / f"{name}.json"))

    sources.append(("379612398", folder / "rerun-1024" / f"{name}.json"))
    final = folder / "rerun-2048" / f"{name}.json"
    if final.exists():
        sources.append(("379628095", final))

    expected = {case["id"]: case for case in cases}
    if len(expected) != len(cases):
        raise ValueError(f"Duplicate reference case in {name}")

    complete = {}
    pending = set(expected)
    for run, source in sources:
        attempts = json.loads(source.read_bytes())
        if sorted(row["case"]["id"] for row in attempts) != sorted(pending):
            raise ValueError(f"Wrong set of cases or duplicate IDs in {source}")

        for row in attempts:
            case_id = row["case"]["id"]
            case = expected[case_id]
            if row["case"] != case:
                raise ValueError(f"Input differs from the reference for {case_id}")
            if "failure" in row:
                continue

            scores = {}
            for stage in stages:
                answer = row[stage]
                evidence = answer["evidence_id"] in case["evidence_ids"]
                verdict = answer["verdict"] == case["verdict"]
                if evidence != answer["selection_correct"] or verdict != answer["verdict_correct"]:
                    raise ValueError(f"Saved score differs for {case_id}, {stage}")
                scores[stage] = {"evidence_correct": evidence, "verdict_correct": verdict}
            complete[case_id] = scores
            pending.remove(case_id)
            if case_id in provenance:
                raise ValueError(f"Duplicate scored case across batches: {case_id}")
            provenance[case_id] = run

    if pending:
        raise ValueError(f"Missing completed results for {name}: {sorted(pending)}")
    groups[group].extend(complete[case["id"]] for case in cases)

groups["Statistical sample"] = groups["MAKSTAT"] + groups["Eurostat"]
groups["All claims"] = groups["Statistical sample"] + groups["Pilot"]

summary = {}
for group, cases in groups.items():
    scores = {}
    for stage in stages:
        scores[stage] = {
            "evidence_correct": sum(case[stage]["evidence_correct"] for case in cases),
            "verdict_correct": sum(case[stage]["verdict_correct"] for case in cases),
        }
    summary[group] = {"cases": len(cases), "scores": scores}

output = {"groups": summary, "scored_run_by_case": provenance}
with (folder / "scores.json").open("w", encoding="utf-8", newline="\n") as file:
    json.dump(output, file, ensure_ascii=False, indent=2)
    file.write("\n")

for group, result in summary.items():
    print(group, result["cases"], *(result["scores"][stage] for stage in ("draft", "debate_3", "self_revision_6")))

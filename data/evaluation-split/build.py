import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


output = Path(__file__).resolve().parent
data = output.parent
phases = ("development-iteration", "development-check", "held-out")
rng = random.Random(2031)


def catalogue_bytes(record):
    return len(f"ID: {record['id']}\nНаслов: {record['title']}\nТекст: {record['text']}\n\n".encode())


def pick_groups(entries, already_chosen, target):
    """Fill the target by taking groups from tables furthest below their share."""
    available = defaultdict(list)
    table_total = Counter()
    table_selected = Counter()
    for key, rows in entries.items():
        table = key[0]
        table_total[table] += len(rows)
        if key in already_chosen:
            table_selected[table] += len(rows)
        else:
            available[table].append(key)
    for keys in available.values():
        rng.shuffle(keys)

    chosen = set(already_chosen)
    remaining = target - sum(table_selected.values())
    while remaining > 0:
        tables = [table for table, keys in available.items()
                  if any(len(entries[key]) <= remaining for key in keys)]
        if not tables:
            break
        table = max(tables, key=lambda name: (
            target * table_total[name] / sum(table_total.values()) - table_selected[name], name
        ))
        keys = available[table]
        index = next(i for i, key in enumerate(keys) if len(entries[key]) <= remaining)
        key = keys.pop(index)
        chosen.add(key)
        table_selected[table] += len(entries[key])
        remaining -= len(entries[key])
    return chosen


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def write_member(archive, name, value):
    member = ZipInfo(name, date_time=(2026, 12, 9, 0, 0, 0))
    archive.writestr(member, json_text(value).encode(), compress_type=ZIP_DEFLATED)


pilot = json.loads((data / "pilot-v1.json").read_bytes())
packed = {phase: {} for phase in phases}
packed[phases[0]]["pilot/data/pilot-v1.json"] = pilot
series_split = {}
known_cases = {case["id"] for case in pilot["cases"]}

# Targets are evidence records. Each statistical record contributes three claims.
for corpus, iteration_target, development_target in [("makstat", 78, 274), ("eurostat", 72, 216)]:
    with ZipFile(data / corpus / "batches.zip") as archive:
        provenance = json.loads(archive.read("provenance.json"))
        originals = {name: json.loads(archive.read(name)) for name in provenance["batches"]}
    records = provenance["records"]
    tables = provenance["tables"]
    evidence = {}
    cases = defaultdict(list)
    sources = {}
    for dataset in originals.values():
        for source in dataset["sources"]:
            sources[source["id"]] = source
        for record in dataset["evidence"]:
            assert record["id"] not in evidence
            evidence[record["id"]] = record
        for case in dataset["cases"]:
            record_id, = case["evidence_ids"]
            assert case["id"] not in known_cases
            cases[record_id].append(case)
            known_cases.add(case["id"])

    entries = defaultdict(list)
    key_by_record = {}
    require_iteration = set()
    for record_id, detail in records.items():
        source_id = detail["source_id"]
        if corpus == "makstat":
            key = (source_id, detail["scope"])
            # Keep likely overlaps with the reviewed pilot's aggregate GDP and waste figures.
            pilot_overlap = (
                source_id == "makstat-14"
                or source_id in {"makstat-02", "makstat-17"}
                and "бруто-домашен производ" in detail["scope"].casefold()
            )
        else:
            coordinate = dict(zip(tables[source_id]["coordinates"], next(iter(detail["cells"].values()))["key"]))
            key = (source_id, tuple(value for name, value in coordinate.items() if name != "time"))
            pilot_overlap = coordinate.get("geo") == "MK" and (
                source_id == "eurostat-env-wasmun"
                or source_id == "eurostat-nama-10-gdp" and coordinate.get("na_item") == "B1GQ"
                or source_id in {"eurostat-lfsa-ergan", "eurostat-lfsa-urgan"}
                and coordinate.get("sex") == "T"
                and coordinate.get("age") in {"Y15-64", "Y15-74"}
            )
        entries[key].append(record_id)
        key_by_record[record_id] = key
        if pilot_overlap:
            require_iteration.add(key)

    assert set(evidence) == set(records) == set(cases)
    assert all(len(rows) == 3 and len({c["verdict"] for c in rows}) == 3 for rows in cases.values())

    original_evidence = set()
    for number in (1, 2):
        name = f"batch-{number:03}/data/pilot-v1.json"
        original = originals[name]
        packed[phases[0]][f"{corpus}-original-{name}"] = original
        for record in original["evidence"]:
            original_evidence.add(record["id"])
            require_iteration.add(key_by_record[record["id"]])

    iteration = pick_groups(entries, require_iteration, iteration_target)
    development = pick_groups(entries, iteration, development_target)
    assert sum(len(entries[key]) for key in iteration) == iteration_target
    assert sum(len(entries[key]) for key in development) == development_target

    for phase, keys in zip(phases, (iteration, development - iteration, set(entries) - development)):
        ids = sorted(record_id for key in keys for record_id in entries[key])
        for record_id in ids:
            series_split[record_id] = phase
        ids = [record_id for record_id in ids if record_id not in original_evidence]
        rng.shuffle(ids)
        bins = []
        for record_id in ids:
            record = evidence[record_id]
            detail = records[record_id]
            for bucket in bins:
                if len(bucket) == 14 or sum(catalogue_bytes(evidence[i]) for i in bucket) + catalogue_bytes(record) > 3900:
                    continue
                if any(key_by_record[i] == key_by_record[record_id] for i in bucket):
                    continue
                # Preserve the construction rule for missing observations in each catalogue.
                if any(
                    (corpus == "eurostat" or records[i]["topic"] == detail["topic"])
                    and records[i]["withheld_year"] != detail["withheld_year"]
                    for i in bucket
                ):
                    continue
                if corpus == "makstat" and any(
                    evidence[i]["title"] == record["title"] and records[i]["scope"] == detail["scope"]
                    for i in bucket
                ):
                    continue
                bucket.append(record_id)
                break
            else:
                bins.append([record_id])

        for number, bucket in enumerate(bins, 1):
            batch_cases = [case for record_id in bucket for case in cases[record_id]]
            rng.shuffle(batch_cases)
            packed[phase][f"{corpus}-split-{number:03}/data/pilot-v1.json"] = {
                "sources": [sources[source_id] for source_id in sorted({records[i]["source_id"] for i in bucket})],
                "evidence": [evidence[record_id] for record_id in bucket],
                "cases": batch_cases,
            }

    for ids in entries.values():
        assert len({series_split[record_id] for record_id in ids}) == 1


manifest = {"seed": 2031, "splits": {}}
written = set()
for phase, batches in packed.items():
    summary = {"cases": 0, "batches": len(batches), "datasets": {}, "files": {}}
    with ZipFile(output / f"{phase}.zip", "w") as archive:
        for name, dataset in batches.items():
            group = name.split("-", 1)[0].split("/", 1)[0]
            case_ids = [case["id"] for case in dataset["cases"]]
            assert len(case_ids) == len(set(case_ids)) and written.isdisjoint(case_ids)
            written.update(case_ids)
            if group != "pilot":
                assert all(series_split[e["id"]] == phase for e in dataset["evidence"])
                assert len(dataset["evidence"]) <= 14
                assert sum(catalogue_bytes(e) for e in dataset["evidence"]) <= 3900
            summary["cases"] += len(case_ids)
            entry = summary["datasets"].setdefault(group, {"cases": 0, "verdicts": Counter()})
            entry["cases"] += len(case_ids)
            entry["verdicts"].update(case["verdict"] for case in dataset["cases"])
            summary["files"][name] = len(case_ids)
            write_member(archive, name, dataset)
    manifest["splits"][phase] = summary
    print(phase, summary["cases"], summary["batches"], "batches")
assert written == known_cases and len(written) == 9720
(output / "manifest.json").write_text(json_text(manifest), encoding="utf-8", newline="\n")

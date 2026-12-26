"""Build a frozen evidence collection and audit the statistical reference labels."""

import argparse
import json
from collections import defaultdict
from decimal import Decimal
from itertools import product
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--phase", action="append", choices=("development-iteration", "development-check", "held-out"))
parser.add_argument("--reviewed-labels", type=Path, help="Optional whole-collection verdicts reviewed against the frozen evidence")
args = parser.parse_args()
data = Path(__file__).resolve().parent / "data"
phases = args.phase or ["development-iteration", "development-check", "held-out"]

pilot = json.loads((data / "pilot-v1.json").read_bytes())
evidence = list(pilot["evidence"])
audit = {
    c["id"]: {"verdict": c["verdict"], "status": "pilot-reviewed-in-original-context", "evidence_sets": []}
    for c in pilot["cases"]
}

for corpus in ("makstat", "eurostat"):
    dataset = json.loads((data / corpus / f"{corpus}-v1.json").read_bytes())
    evidence.extend(dataset["evidence"])
    with ZipFile(data / corpus / "batches.zip") as archive:
        provenance = json.loads(archive.read("provenance.json"))

    details = provenance["records"]
    series_for = {}
    visible = defaultdict(lambda: defaultdict(list))
    for record_id, detail in details.items():
        source = detail["source_id"]
        if corpus == "makstat":
            series = (source, detail["scope"])
        else:
            dimensions = provenance["tables"][source]["coordinates"]
            cell = next(iter(detail["cells"].values()))
            series = (source, tuple(value for name, value in zip(dimensions, cell["key"]) if name != "time"))
        series_for[record_id] = series
        for year in map(str, detail["visible_years"]):
            visible[series][year].append((record_id, Decimal(detail["cells"][year]["value"])))

    # The metadata identifies equivalent measures in these tables. Verify their shared
    # visible years before allowing either record as evidence.
    if corpus == "makstat":
        equivalent_series = [
            (("makstat-02", "Сектор: Бруто-домашен производ; Мерки: тековни цени (мил. денари)"),
             ("makstat-17", "Категории: Бруто-домашен производ (пазарни цени); Мерки: тековни цени (во милиони денари)")),
            (("makstat-02", "Сектор: Додадена вредност; Мерки: тековни цени (мил. денари)"),
             ("makstat-17", "Категории: Бруто-додадена вредност (основни цени); Мерки: тековни цени (во милиони денари)")),
            (("makstat-02", "Сектор: Нето-даноци на производи; Мерки: тековни цени (мил. денари)"),
             ("makstat-17", "Категории: Даноци на производи, нето; Мерки: тековни цени (во милиони денари)")),
            (("makstat-03", "Вид на музејот: Вкупно"), ("makstat-11", "Вид на музејот: Вкупно")),
        ]
        for primary, alias in equivalent_series:
            common_years = visible[primary].keys() & visible[alias].keys()
            assert common_years
            for year in common_years:
                assert len({value for _, value in visible[primary][year] + visible[alias][year]}) == 1
            for year, observations in visible[alias].items():
                visible[primary][year].extend(observations)
            for record_id in series_for:
                if series_for[record_id] == alias:
                    series_for[record_id] = primary

    for case in dataset["cases"]:
        record_id, = case["evidence_ids"]
        rule = details[record_id]["rules"][case["id"]]
        periods = [rule["year"]] if rule["type"] == "exact" else rule["years"]
        observations = [visible[series_for[record_id]].get(str(year), []) for year in periods]
        entry = {"verdict": case["verdict"], "evidence_sets": []}
        if not all(observations):
            entry["status"] = "insufficient-in-source-series"
            entry["verdict"] = "недоволно докази"
        elif any(len({value for _, value in candidates}) > 1 for candidates in observations):
            entry["status"] = "conflicting-source-series"
        else:
            values = [candidates[0][1] for candidates in observations]
            if rule["type"] == "exact":
                agrees = values[0] == Decimal(rule["value"])
            else:
                agrees = values[0] > values[1] if rule["larger"] else values[0] < values[1]
            entry["verdict"] = "поткрепено" if agrees else "противречи на доказите"
            entry["status"] = "verified-in-source-series"
            combinations = {tuple(sorted({record for record, _ in items})) for items in product(*observations)}
            entry["evidence_sets"] = sorted(group for group in combinations if not any(set(other) < set(group) for other in combinations))
        audit[case["id"]] = entry


record_ids = {r["id"] for r in evidence}
assert len(evidence) == len(record_ids) == 3243
if args.reviewed_labels:
    reviewed = json.loads(args.reviewed_labels.read_bytes())
    for case_id, entry in reviewed.items():
        verdict = entry["verdict"]
        groups = entry["evidence_sets"]
        if case_id not in audit or not entry["note"].strip():
            raise ValueError(f"Unknown case ID or missing audit note: {case_id}")
        if verdict not in {"поткрепено", "противречи на доказите", "недоволно докази"}:
            raise ValueError(f"Unknown verdict for {case_id}")
        if bool(groups) != (verdict != "недоволно докази") or any(not group or not set(group) <= record_ids for group in groups):
            raise ValueError(f"Invalid sufficient evidence sets for {case_id}")
        audit[case_id] = {**entry, "status": "reviewed-whole-collection"}


def write_json(archive, name, value):
    entry = ZipInfo(name, date_time=(2026, 12, 9, 0, 0, 0))
    archive.writestr(entry, json.dumps(value, ensure_ascii=False).encode(), compress_type=ZIP_DEFLATED)


args.output.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(args.output, "w", compression=ZIP_DEFLATED) as output:
    write_json(output, "evidence.json", evidence)
    for phase in phases:
        names = []
        with ZipFile(data / "evaluation-split" / f"{phase}.zip") as split:
            for name in split.namelist():
                records = json.loads(split.read(name))["cases"]
                batch = name.split("/", 1)[0]
                names.append(batch)
                paired = [{"case": case, "reference": audit[case["id"]]} for case in records]
                write_json(output, f"{phase}/{batch}.json", paired)
        write_json(output, f"{phase}/batches.json", names)

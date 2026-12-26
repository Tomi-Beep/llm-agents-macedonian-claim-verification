"""Build and validate the fixed evidence inputs for the held-out verification study."""

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from decimal import Decimal
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tokenizers import Tokenizer

from collection_retrieval import build_index, evidence_hit, passage, rank_evidence
from audit_collection_references import audit_missing_observation, load_observations, periods_needed, verdict_for_values


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input", type=Path, required=True, help="Archive produced by build-collection.py")
parser.add_argument("--tokenizer", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()

data = Path(__file__).resolve().parent / "data"
details, series, visible = load_observations(data)

with ZipFile(args.input) as archive:
    evidence = json.loads(archive.read("evidence.json"))
    batches = json.loads(archive.read("held-out/batches.json"))
    batch_rows = {batch: json.loads(archive.read(f"held-out/{batch}.json")) for batch in batches}
    development_records = set()
    for phase in ("development-iteration", "development-check"):
        for batch in json.loads(archive.read(f"{phase}/batches.json")):
            for item in json.loads(archive.read(f"{phase}/{batch}.json")):
                development_records.update(item["case"]["evidence_ids"])

tokenizer = Tokenizer.from_file(str(args.tokenizer))
texts = {record["id"]: passage(record) for record in evidence}
token_counts = {key: len(tokenizer.encode(text).ids) for key, text in texts.items()}
postings, lengths, average = build_index(evidence)
counts = Counter()
verdict_counts = Counter()
equivalent_ids = defaultdict(set)
for rows in batch_rows.values():
    for item in rows:
        anchor, = item["case"]["evidence_ids"]
        for group in item["reference"]["evidence_sets"]:
            if len(group) == 1:
                equivalent_ids[anchor].update(group)


def add_reference_evidence(shortlist, reference, case_id):
    if evidence_hit(shortlist, reference):
        return shortlist
    possible = [group for group in reference["evidence_sets"]
                if len(group) <= 31 and sum(token_counts[key] for key in group) <= 3700]
    if not possible:
        raise ValueError(f"Reference exceeds shortlist budget: {case_id}")
    required = min(possible, key=lambda group: (len(set(group) - set(shortlist)), group))
    missing = sorted(set(required) - set(shortlist))
    while len(shortlist) + len(missing) > 31 or sum(token_counts[key] for key in shortlist + missing) > 3700:
        shortlist.remove(next(key for key in reversed(shortlist) if key not in required))
    rng = random.Random(case_id)
    for key in missing:
        shortlist.insert(rng.randrange(len(shortlist) + 1), key)
    return shortlist


method_counts = Counter()
changes_by_verdict = Counter()
case_audit = []
period_records = defaultdict(set)
source_period_records = defaultdict(set)
for record_id, detail in details.items():
    for year in map(str, detail["visible_years"]):
        period_records[year].add(record_id)
        source_period_records[(detail["source_id"], detail.get("geo", "MK"), year)].add(record_id)
for batch, rows in batch_rows.items():
    for item in rows:
        case, reference = item["case"], item["reference"]
        anchor, = case["evidence_ids"]
        detail = details[anchor]
        was_insufficient = not reference["evidence_sets"]
        uncertain = []
        original_verdict = reference["verdict"]
        original_status = reference["status"]
        if was_insufficient:
            counts["insufficient_claims_audited"] += 1
            # Check every series indexed from the full frozen evidence collection,
            # including possible cross-source and arithmetic alternatives.
            verdict, groups, uncertain, method = audit_missing_observation(case, anchor, details, series, visible)
            withheld = str(detail["withheld_year"])
            # Check the whole source table and country, including all subgroups.
            # For this frozen collection no other record reports the missing year.
            same_source = source_period_records[(detail["source_id"], detail.get("geo", "MK"), withheld)]
            if same_source:
                raise ValueError(f"Unreviewed same-table observation: {case['id']}")
            if method == "numerical-derivation":
                rule = detail["rules"][case["id"]]
                # Independently validate the proof against the frozen source value.
                # These withheld values are never supplied to the model as evidence.
                source_verdict = verdict_for_values(rule, [Decimal(detail["cells"][year]["value"])
                                                           for year in periods_needed(rule)])
                if verdict != source_verdict:
                    verdict, groups, uncertain, method = original_verdict, [], groups, "unresolved-derivation"
            reference["original_verdict"] = original_verdict
            reference["verdict"] = verdict
            reference["evidence_sets"] = groups
            if groups:
                counts["insufficient_reclassified"] += 1
                case["verdict"] = verdict
            method_counts[method] += 1
            reference["audit_method"] = method
            reference["full_collection_status"] = ("decisive-evidence-found" if groups else
                                                     "potential-alternative-evidence" if uncertain else
                                                     "no-sufficient-reported-observations")
            reference["uncertain_evidence_sets"] = uncertain
            reference["audited_periods"] = periods_needed(detail["rules"][case["id"]])
            reference["reported_missing_period_records_in_collection"] = len(period_records[withheld])
        else:
            # Keep the established labels. Also accept newly identified equivalent
            # direct observations if they agree with the existing reference verdict.
            verdict, groups, alternatives, method = audit_missing_observation(case, anchor, details, series, visible)
            if verdict == reference["verdict"] and groups:
                reference["evidence_sets"] = sorted({tuple(g) for g in reference["evidence_sets"] + groups})
            if alternatives:
                counts["answerable_cases_with_possible_alternative"] += 1
            reference["full_collection_status"] = original_status
        reference["reference_record"] = anchor
        reference["development_overlap"] = bool(equivalent_ids[anchor] & development_records)

        ranked = rank_evidence(case["claim"], postings, lengths, average)
        raw = ranked[:31]
        while sum(token_counts[key] for key in raw) > 3700:
            raw.pop()
        shortlist = list(raw)
        removed = []
        if reference["evidence_sets"]:
            reference["status"] = "verified-with-sufficient-evidence"
            hit = evidence_hit(raw, reference)
            counts["raw_retrieval_hits"] += bool(hit)
            if not hit:
                counts["reference_evidence_insertions"] += 1
                shortlist = add_reference_evidence(shortlist, reference, case["id"])
            assert evidence_hit(shortlist, reference)
        elif uncertain:
            # Remove only a record that actually completes an unresolved proof in
            # this claim's original BM25 shortlist. Keep every other ranked record.
            reference["status"] = "verified-insufficient-in-shortlist"
            counts["full_collection_ambiguous"] += 1
            for group in uncertain:
                if set(group) <= set(shortlist):
                    key = next((key for key in reversed(shortlist) if key in group and key != anchor), anchor)
                    shortlist.remove(key)
                    removed.append(key)
            assert not any(set(group) <= set(shortlist) for group in uncertain)
            counts["ambiguous_shortlists_adjusted"] += bool(removed)
        else:
            reference["status"] = "verified-insufficient-reported-observations"
        assert len(shortlist) <= 31 and len(shortlist) == len(set(shortlist)) and sum(token_counts[key] for key in shortlist) <= 3700
        assert shortlist
        item["verification_shortlist"] = shortlist
        reference["removed_uncertain_records"] = removed
        counts["cases"] += 1
        counts["shortlists_changed"] += shortlist != raw
        changes_by_verdict[original_verdict] += shortlist != raw
        counts["known_development_overlap"] += reference["development_overlap"]
        verdict_counts[reference["verdict"]] += 1
        if was_insufficient:
            case_audit.append({"id": case["id"], "source_record": anchor, "periods": reference["audited_periods"],
                               "original_verdict": original_verdict, "verdict": reference["verdict"],
                               "full_collection_status": reference["full_collection_status"],
                               "reported_missing_period_records_in_collection": reference["reported_missing_period_records_in_collection"],
                               "method": reference["audit_method"], "evidence_sets": reference["evidence_sets"],
                               "uncertain_evidence_sets": uncertain, "removed_from_shortlist": removed})
    print(f"Audited {batch}: {counts['cases']}/8220", flush=True)


assert counts["cases"] == 8220
assert len({item["case"]["id"] for rows in batch_rows.values() for item in rows}) == counts["cases"]
assert sum(verdict_counts.values()) == 8220

# Divide whole batches by case count. Each claim belongs to exactly one job.
parts = [[], []]
part_sizes = [0, 0]
for batch in sorted(batches, key=lambda key: (-len(batch_rows[key]), key)):
    part = min((0, 1), key=lambda x: part_sizes[x])
    parts[part].append(batch)
    part_sizes[part] += len(batch_rows[batch])
assert set(parts[0]).isdisjoint(parts[1]) and set(parts[0] + parts[1]) == set(batches)
audit = {"scope": "full collection reported observations, with targeted handling of unresolved proofs",
         "evidence_records_examined": len(evidence), "structured_records_indexed": len(details),
         "pilot_passages_reviewed": len(evidence) - len(details), "counts": dict(counts), "verdicts": dict(verdict_counts),
         "audit_methods": dict(method_counts), "shortlist_changes_by_original_verdict": dict(changes_by_verdict),
         "parts": [{"batches": part, "claims": size} for part, size in zip(parts, part_sizes)]}

args.output.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(args.input) as original, ZipFile(args.output, "w", compression=ZIP_DEFLATED) as output:
    for name in original.namelist():
        if not name.startswith("held-out/") or name == "held-out/batches.json":
            output.writestr(original.getinfo(name), original.read(name))
    for batch, rows in batch_rows.items():
        member = ZipInfo(f"held-out/{batch}.json", date_time=(2026, 12, 9, 0, 0, 0))
        output.writestr(member, json.dumps(rows, ensure_ascii=False).encode(), compress_type=ZIP_DEFLATED)
    for name, value in (("held-out/parts.json", audit["parts"]), ("held-out/reference-audit.json", audit), ("held-out/insufficient-claim-audit.json", case_audit)):
        member = ZipInfo(name, date_time=(2026, 12, 9, 0, 0, 0))
        output.writestr(member, json.dumps(value, ensure_ascii=False, indent=2).encode(), compress_type=ZIP_DEFLATED)
print(json.dumps(audit, ensure_ascii=False, indent=2))

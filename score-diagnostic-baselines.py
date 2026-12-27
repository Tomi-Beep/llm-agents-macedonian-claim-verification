"""Reproduce the three diagnostic baselines from the paper.

Run from the project root with Python 3.10 or newer:
    python score-diagnostic-baselines.py
"""

import json
import re
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

S, C, N = 'поткрепено', 'противречи на доказите', 'недоволно докази'
labels = (S, C, N)

FINAL_STAGES = ("draft", "debate_3", "self_revision_6")
year_re = re.compile(r'\b((?:19|20)\d{2}(?:[/-](?:19|20)\d{2})?)\s+(?:учебна\s+)?година\b',re.I)
compare_re = re.compile(r'\b(поголем[аои]?|помал[аои]?)\s+отколку\s+во\b',re.I)
number = r'[−-]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?'
obs_re = re.compile(r'\b((?:19|20)\d{2}(?:[/-](?:19|20)\d{2})?):\s*('+number+r')')


def parse_number(text):
    return Decimal(text.replace(".", "").replace(",", ".").replace("−", "-"))


def features(claim):
    years = [int(year[:4]) for year in year_re.findall(claim)]
    is_comparison = bool(compare_re.search(claim))
    return years[0] if years else 0, years[-1] if len(years) > 1 else 0, is_comparison


def train_lookup(development):
    exact = defaultdict(Counter)
    fallback = defaultdict(Counter)
    majority = Counter()
    for case in development:
        first, second, comparison = features(case["claim"])
        verdict = case["verdict"]
        exact[first, second, comparison][verdict] += 1
        fallback[first, comparison][verdict] += 1
        majority[verdict] += 1

    def predict(claim):
        first, second, comparison = features(claim)
        votes = exact.get((first, second, comparison)) or fallback.get((first, comparison)) or majority
        # Counter resolves ties in development archive order.
        return votes.most_common(1)[0][0], set()

    return predict


def parse_claim(claim):
    years = year_re.findall(claim)
    comparison = compare_re.search(claim)
    if comparison and len(years) == 2:
        return years, comparison.group(1).lower().startswith('поголем')
    if len(years) == 1:
        rest = re.sub(r'„[^“]*“|\([^)]*\)|\b\d+\s+до\s+\d+\s+години\b|\b\d+\s*[-–]\s*\d+\b','',year_re.sub('', claim))
        found = re.findall(number, rest)
        if found:
            return years, parse_number(found[-1])
    return years, None

def numeric_rule(claim, passage):
    years, operation = parse_claim(claim)
    values = {year: parse_number(value) for year, value in obs_re.findall(passage["text"])}
    if isinstance(operation, bool) and all(year in values for year in years):
        first, second = (values[year] for year in years)
        matches = first > second if operation else first < second
    elif isinstance(operation, Decimal) and years[0] in values:
        matches = values[years[0]] == operation
    else:
        return N, set()
    return (S if matches else C), {passage["id"]}


def id_and_year_rule(claim, passage):
    first, _, comparison = features(claim)
    years = {int(year[:4]) for year in re.findall(r"\b((?:19|20)\d{2}(?:[/-](?:19|20)\d{2})?):", passage["text"])}
    if first not in years or not passage["id"].startswith("eu-"):
        return N, set()
    odd = int(passage["id"].rsplit("-", 1)[1]) % 2 == 1
    return (S if odd != comparison else C), {passage["id"]}


def read_json(archive, member):
    return json.loads(archive.read(member))


def predict_on_test(lookup, records, alternative_proofs):
    with ZipFile("results/held-out-answers.zip") as archive:
        for member in archive.namelist():
            for row in read_json(archive, member)["rows"]:
                if not all(stage in row.get("answers", {}) for stage in FINAL_STAGES):
                    continue
                ref = row["reference"]
                if ref["full_collection_status"] == "potential-alternative-evidence":
                    continue
                case = row["case"]
                claim = case["claim"]
                first = records[row["retrieval"]["31"]["ids"][0]]
                accepted = [set(proof) for proof in ref["evidence_sets"]]
                if case["id"] in alternative_proofs:
                    accepted.append(set(alternative_proofs[case["id"]]))
                provider = "eurostat" if case["id"].startswith("eu-") else "makstat"
                guesses = {"claim_only": lookup(claim), "numeric": numeric_rule(claim, first)}
                if provider == "eurostat":
                    guesses["id_and_year"] = id_and_year_rule(claim, first)
                for method, (verdict, citations) in guesses.items():
                    correct = verdict == ref["verdict"]
                    fully_correct = correct and (verdict == N or any(group <= citations for group in accepted))
                    yield method, provider, ref["verdict"], verdict, fully_correct


def main():
    with ZipFile("data/evaluation-split/final-audited-collection.zip") as archive:
        records = {row["id"]: row for row in read_json(archive, "evidence.json")}
        development = [
            row["case"]
            for phase in ("development-iteration", "development-check")
            for batch in read_json(archive, f"{phase}/batches.json")
            for row in read_json(archive, f"{phase}/{batch}.json")
            if row["case"]["id"].startswith(("eu-", "ms-"))
        ]
    assert len(development) == 1470
    alternatives = json.loads(Path("results/held-out-rescoring.json").read_bytes())["alternative_proofs"]
    scores = defaultdict(Counter)
    for method, provider, reference, prediction, fully_correct in predict_on_test(
        train_lookup(development), records, alternatives
    ):
        for group in (("all", provider) if method != "id_and_year" else (provider,)):
            scores[method, group][reference, prediction, fully_correct] += 1

    for (method, group), counts in sorted(scores.items()):
        total = counts.total()
        verdict_correct = sum(n for (a, b, _), n in counts.items() if a == b)
        insufficient_correct = sum(n for (a, b, _), n in counts.items() if a == b == N)
        insufficient_gold = sum(n for (a, _, _), n in counts.items() if a == N)
        insufficient_predicted = sum(n for (_, b, _), n in counts.items() if b == N)
        print(f"{method} / {group}: N={total:,}")
        print(f"  Verdict accuracy: {verdict_correct:,}/{total:,} ({verdict_correct/total:.2%})")
        if method != "claim_only":
            joint = sum(n for (_, _, match), n in counts.items() if match)
            print(f"  Fully correct: {joint:,}/{total:,} ({joint/total:.2%})")
        print(f"  Insufficient evidence recall: {insufficient_correct:,}/{insufficient_gold:,} "
              f"({insufficient_correct/insufficient_gold:.2%})")
        print(f"  Insufficient evidence precision: {insufficient_correct:,}/{insufficient_predicted:,} "
              f"({insufficient_correct/insufficient_predicted:.2%})")


if __name__ == "__main__":
    main()

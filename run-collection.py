import argparse
import hashlib
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from zipfile import ZipFile

from claim_verification import ModelResponseError, ask_model, model, verify_claim
from collection_retrieval import build_index, evidence_hit, passage, rank_evidence

shortlist_sizes = (5, 10, *range(20, 32))


def save(path, value):
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for attempt in range(5):
        try:
            pending.replace(path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1)


def bm25(claim):
    return rank_evidence(claim, postings, lengths, average)[:max(shortlist_sizes)]


def chunk_rank(claim, trace):
    # Each input passage is inspected once before any candidates are discarded.
    def nominate(candidates, limit):
        prompt = (
            f"Тврдење: {claim}\nИзбери до {limit} записи што можат да помогнат при проверка. "
            "Задржи и делумен доказ, на пример една од две години. Подреди ги избраните ID "
            "според релевантноста. Врати JSON со поле evidence_ids (празна листа ако нема релевантни записи).\n"
            + "".join(texts[key] for key in candidates)
        )
        fields = {"evidence_ids": {"type": "array", "items": {"type": "string", "enum": candidates}, "maxItems": limit}}
        return ask_model(prompt, fields, "search", model_name=args.model,
                         tokenizer=tokenizer, trace=trace)["evidence_ids"]

    def chunks(candidates):
        batch = []
        size = 0
        for key in candidates:
            if batch and size + record_tokens[key] > 4500:
                yield batch
                batch, size = [], 0
            batch.append(key)
            size += record_tokens[key]
        if batch:
            yield batch

    candidates = [key for chunk in chunks(sorted(texts)) for key in nominate(chunk, 3)]
    while sum(record_tokens[key] for key in candidates) > 4500:
        candidates = [key for chunk in chunks(candidates) for key in nominate(chunk, max(1, len(chunk) // 2))]
    return nominate(candidates, min(20, len(candidates))) if candidates else []


parser = argparse.ArgumentParser(description="Search the full evidence collection, then optionally run verification.")
parser.add_argument("--input", type=Path, required=True)
parser.add_argument("--phase", default="development-iteration")
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--batch", action="append")
parser.add_argument("--case-id", action="append")
parser.add_argument("--method", choices=("bm25", "qwen-chunks"), default="bm25")
parser.add_argument("--search-only", action="store_true")
parser.add_argument("--k", type=int, choices=shortlist_sizes, default=20)
parser.add_argument("--tokenizer", type=Path)
parser.add_argument("--workers", type=int, default=1, choices=(1, 4, 8, 16, 32))
parser.add_argument("--model", default=model, help="Ollama model tag (default: %(default)s).")
args = parser.parse_args()

with ZipFile(args.input) as archive:
    evidence = json.loads(archive.read("evidence.json"))
    batches = json.loads(archive.read(f"{args.phase}/batches.json"))
    all_cases = [row for batch in batches if not args.batch or batch in args.batch
                 for row in json.loads(archive.read(f"{args.phase}/{batch}.json"))]
if args.batch and not set(args.batch) <= set(batches):
    parser.error("unknown batch")
if args.case_id:
    if not set(args.case_id) <= {row["case"]["id"] for row in all_cases}:
        parser.error("unknown case ID")
    all_cases = [row for row in all_cases if row["case"]["id"] in args.case_id]

texts = {record["id"]: passage(record) for record in evidence}
postings, lengths, average = build_index(evidence)

tokenizer = None
record_tokens = {}
if args.tokenizer:
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(args.tokenizer))
    record_tokens = {key: len(tokenizer.encode(value).ids) for key, value in texts.items()}
if tokenizer is None and (not args.search_only or args.method == "qwen-chunks"):
    parser.error("provide --tokenizer for model calls")

configuration = {"phase": args.phase, "method": args.method, "model": args.model, "k": args.k,
                 "search_only": args.search_only, "case_ids": [row["case"]["id"] for row in all_cases],
                 "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
                 "code_sha256": hashlib.sha256(Path(__file__).read_bytes() + Path(__file__).with_name("claim_verification.py").read_bytes()
                                               + Path(__file__).with_name("collection_retrieval.py").read_bytes()).hexdigest(),
                 "tokenizer_sha256": hashlib.sha256(args.tokenizer.read_bytes()).hexdigest() if args.tokenizer else None}
result = {"configuration": configuration, "rows": []}
if args.output.exists():
    result = json.loads(args.output.read_bytes())
    if result["configuration"] != configuration:
        raise SystemExit("Output belongs to a different experiment. Use a new --output path.")

args.output.parent.mkdir(parents=True, exist_ok=True)
stages = ("draft", "debate_1", "debate_2", "debate_3", *(f"self_revision_{i}" for i in range(1, 7)))


def verify_case(item):
    case, reference = item["case"], item["reference"]
    row = {"case": case, "reference": reference, "search_trace": [], "verification_trace": [],
           "workers": args.workers}
    start = time.monotonic()
    try:
        raw = bm25(case["claim"]) if args.method == "bm25" else chunk_rank(case["claim"], row["search_trace"])
    except ModelResponseError as error:
        row["search_error"] = str(error)
    else:
        row["ranked_ids"] = raw
        row["retrieval"] = {}
        for k in shortlist_sizes:
            shortlist = raw[:k]
            if tokenizer is not None:
                # Preserve rank order and reserve room for the instructions, history and replies.
                while shortlist and sum(record_tokens[key] for key in shortlist) > 3700:
                    shortlist.pop()
            row["retrieval"][str(k)] = {"ids": shortlist, "ranked_hit": evidence_hit(raw[:k], reference),
                                       "prompt_hit": evidence_hit(shortlist, reference)}

        if not args.search_only:
            shortlist = list(row["retrieval"][str(args.k)]["ids"])
            row["reference_evidence_added"] = []
            row["stage_errors"] = {}
            try:
                # Supply sufficient reference evidence for the controlled verification comparison.
                if "verification_shortlist" in item:
                    shortlist = item["verification_shortlist"]
                    if len(shortlist) > args.k or sum(record_tokens[key] for key in shortlist) > 3700:
                        raise ModelResponseError("audited shortlist exceeds the budget")
                    if reference["evidence_sets"] and not evidence_hit(shortlist, reference):
                        raise ModelResponseError("audited shortlist lacks reference evidence")
                    if any(set(group) <= set(shortlist) for group in reference.get("uncertain_evidence_sets", [])):
                        raise ModelResponseError("audited shortlist contains an unresolved evidence set")
                    if reference["evidence_sets"] and not row["retrieval"][str(args.k)]["prompt_hit"]:
                        raw_ids = set(row["retrieval"][str(args.k)]["ids"])
                        group = next(group for group in reference["evidence_sets"] if set(group) <= set(shortlist))
                        row["reference_evidence_added"] = sorted(set(group) - raw_ids)
                elif reference["evidence_sets"] and not evidence_hit(shortlist, reference):
                    possible = [group for group in reference["evidence_sets"]
                                if len(group) <= args.k and sum(record_tokens[key] for key in group) <= 3700]
                    if not possible:
                        raise ModelResponseError("reference evidence exceeds the shortlist budget")
                    required = min(possible, key=lambda group: (len(set(group) - set(shortlist)), group))
                    missing = sorted(set(required) - set(shortlist))
                    while len(shortlist) + len(missing) > args.k or sum(record_tokens[key] for key in shortlist + missing) > 3700:
                        shortlist.remove(next(key for key in reversed(shortlist) if key not in required))
                    rng = random.Random(case["id"])
                    for key in missing:
                        shortlist.insert(rng.randrange(len(shortlist) + 1), key)
                    row["reference_evidence_added"] = missing
                row["verification_shortlist"] = shortlist
                if not shortlist:
                    raise ModelResponseError("search returned no evidence candidates")
                row["answers"] = verify_claim(case["claim"], "".join(texts[key] for key in shortlist),
                                              model_name=args.model, shortlist_ids=shortlist, tokenizer=tokenizer,
                                              trace=row["verification_trace"],
                                              stage_errors=row["stage_errors"])
            except ModelResponseError as error:
                row["verification_error"] = str(error)
            else:
                row["scores"] = {}
                for stage in stages:
                    if stage not in row["answers"]:
                        continue
                    answer = row["answers"][stage]
                    verdict = answer["verdict"] == reference["verdict"]
                    cited = evidence_hit(answer["evidence_ids"], reference)
                    row["scores"][stage] = {"verdict_match": verdict, "evidence_match": cited,
                                            "joint_match": (verdict and cited) if cited is not None else None}
    row["seconds"] = round(time.monotonic() - start, 3)
    return row


case_order = {row["case"]["id"]: index for index, row in enumerate(all_cases)}
saved_ids = [row["case"]["id"] for row in result["rows"]]
saved_id_set = set(saved_ids)
if saved_ids != [key for key in case_order if key in saved_id_set]:
    raise SystemExit("Unexpected or duplicate case in checkpoint")
remaining = [item for item in all_cases if item["case"]["id"] not in saved_id_set]

# Only the main thread writes the checkpoint, even if cases finish out of order.
worker_errors = False
with ThreadPoolExecutor(max_workers=args.workers) as pool:
    futures = {pool.submit(verify_case, item): item["case"]["id"] for item in remaining}
    for future in as_completed(futures):
        try:
            row = future.result()
        except Exception as error:
            print(f"Worker error for {futures[future]}: {type(error).__name__}: {error}", flush=True)
            worker_errors = True
            continue
        result["rows"].append(row)
        result["rows"].sort(key=lambda stored: case_order[stored["case"]["id"]])
        save(args.output, result)
        print(f"{len(result['rows'])}/{len(all_cases)} {row['case']['id']} in {row['seconds']}s", flush=True)
if worker_errors:
    raise SystemExit("Some workers failed. Resubmit to resume the missing cases.")

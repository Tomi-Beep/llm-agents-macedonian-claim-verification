import hashlib
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path
from zipfile import ZipFile

import ollama
import httpx

from claim_verification import context_tokens, model


phase, trial = sys.argv[1:3]
part = int(sys.argv[3]) if len(sys.argv) == 4 else None
if phase == "held-out" and part not in (1, 2):
    raise SystemExit("Provide held-out part 1 or 2")
if phase != "held-out" and part is not None:
    raise SystemExit("Parts are defined for held-out only")
job_id = os.environ["SLURM_JOB_ID"]
destination = Path(f"results/{phase}-{trial}" + (f"-part{part}" if part else ""))
destination.mkdir(parents=True, exist_ok=True)
calibration_dir = Path(f"{destination}-calibration") / job_id
calibration_dir.mkdir(parents=True, exist_ok=True)
report_path = Path(f"{destination}-parallelism.json")
levels = (1, 4, 8, 16, 32)

with ZipFile("collection.zip") as archive:
    batches = json.loads(archive.read(f"{phase}/batches.json"))
    if part:
        plan = json.loads(archive.read("held-out/parts.json"))
        batches = plan[part - 1]["batches"]
        print(f"Held-out part {part}: {plan[part - 1]['claims']} claims in {len(batches)} batches", flush=True)
    if not batches:
        raise SystemExit(f"No batches for {phase}")
    iteration_batches = json.loads(archive.read("development-iteration/batches.json"))
    iteration_cases = [row for batch in iteration_batches
                       for row in json.loads(archive.read(f"development-iteration/{batch}.json"))]

# Use the same 32 earlier development claims to compare every worker count.
sample = []
if not part:
    rng = random.Random(2031)
    for prefix in ("ms-", "eu-"):
        for status in ("verified-in-source-series", "insufficient-in-source-series"):
            ids = sorted(row["case"]["id"] for row in iteration_cases
                         if row["case"]["id"].startswith(prefix) and row["reference"]["status"] == status)
            sample.extend(rng.sample(ids, 8))

hardware = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                   text=True).strip()
fingerprint = hashlib.sha256(b"".join(Path(name).read_bytes() for name in (
    "collection.zip", "tokenizer.json", "run-collection.py", "claim_verification.py", "collection_retrieval.py",
    "run-collection-job.py"
))).hexdigest()
report = {"model": model, "hardware": hardware, "fingerprint": fingerprint, "sample_ids": sample,
          "attempts": {}, "selected_workers": None}
if report_path.exists():
    saved = json.loads(report_path.read_bytes())
    if saved["fingerprint"] == fingerprint and saved["hardware"] == hardware:
        report = saved

client = ollama.Client(timeout=180)
server = None


def save_report():
    pending = report_path.with_suffix(".tmp")
    pending.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    pending.replace(report_path)


def stop_server():
    global server
    if server is not None and server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    server = None


def require_gpu():
    loaded = client.ps().models
    if not any(entry.size and entry.size_vram == entry.size for entry in loaded):
        raise RuntimeError("Ollama did not load the model entirely on the allocated GPU")


def start_server(workers):
    global server, client
    stop_server()
    print(f"Starting Ollama with {workers} parallel requests", flush=True)
    env = dict(os.environ, OLLAMA_NUM_PARALLEL=str(workers))
    with (calibration_dir / f"ollama-{workers}.log").open("a", encoding="utf-8") as log:
        server = subprocess.Popen(["ollama", "serve"], env=env, stdout=log, stderr=subprocess.STDOUT)
    for attempt in range(30):
        if server.poll() is not None:
            raise RuntimeError("Ollama exited during startup")
        try:
            ollama.Client(timeout=2).list()
            break
        except (ConnectionError, ollama.ResponseError, httpx.HTTPError, TimeoutError, OSError):
            time.sleep(2)
    else:
        raise RuntimeError("Ollama did not become ready")
    client = ollama.Client(timeout=180)
    try:
        client.show(model)
    except ollama.ResponseError as error:
        if error.status_code != 404:
            raise
        subprocess.run(["ollama", "pull", model], check=True, timeout=900)
    client.generate(model, "OK", options={"num_ctx": context_tokens, "num_predict": 1})
    require_gpu()
    subprocess.run(["ollama", "ps"], check=True)


def run_cases(workers, run_phase, output, filters, *, timeout=None):
    command = [sys.executable, "-u", "run-collection.py", "--input", "collection.zip", "--phase", run_phase,
               "--tokenizer", "tokenizer.json", "--method", "bm25", "--k", "31", "--workers", str(workers),
               "--output", str(output), *filters]
    subprocess.run(command, check=True, timeout=timeout)


try:
    for workers in (() if part else levels):
        if str(workers) in report["attempts"]:
            continue
        output = calibration_dir / f"workers-{workers}.json"
        try:
            start_server(workers)
            start = time.monotonic()
            run_cases(workers, "development-iteration", output,
                      [part for case_id in sample for part in ("--case-id", case_id)], timeout=45 * 60)
            seconds = time.monotonic() - start
            require_gpu()
            rows = json.loads(output.read_bytes())["rows"]
            if len(rows) != len(sample):
                raise RuntimeError("Calibration did not attempt all 32 claims")
            complete = sum(all(stage in row.get("scores", {}) for stage in ("draft", "debate_3", "self_revision_6"))
                           for row in rows)
            result = {"attempted": len(rows), "completed": complete, "seconds": round(seconds, 2),
                      "complete_claims_per_minute": round(60 * complete / seconds, 4), "output": str(output)}
        except (RuntimeError, subprocess.SubprocessError, ollama.ResponseError, httpx.HTTPError, ConnectionError, TimeoutError) as error:
            result = {"error": str(error)[:500]}
        finally:
            stop_server()
        report["attempts"][str(workers)] = result
        save_report()
        print(f"Calibration {workers}: {result}", flush=True)

    if part:
        selected = 16
        successful = [1, 4, 8, 16]
        report["selection_basis"] = "Frozen from development evaluation Slurm job 4680"
    else:
        successful = [workers for workers in levels if report["attempts"][str(workers)].get("completed", 0) > 0]
        if not successful:
            raise SystemExit("No parallel configuration completed a calibration workflow. See the calibration logs.")
        best_completion = max(report["attempts"][str(workers)]["completed"] for workers in successful)
        # Allow one response failure relative to the most reliable result on this small sample.
        candidates = [workers for workers in successful if report["attempts"][str(workers)]["completed"] >= best_completion - 1]
        selected = max(candidates, key=lambda workers: (report["attempts"][str(workers)]["complete_claims_per_minute"], -workers))
    report["selected_workers"] = selected
    save_report()
    print(f"Selected {selected} parallel claims. Starting {phase}.", flush=True)

    # If a tested configuration becomes unavailable, resume only missing cases at a smaller tested level.
    fallback = [selected] + sorted((workers for workers in successful if workers < selected), reverse=True)
    workers = fallback.pop(0)
    for batch in batches:
        output = destination / f"{batch}.json"
        while True:
            try:
                if server is None or server.poll() is not None:
                    start_server(workers)
                print(f"{phase} / {batch} / {workers} parallel claims", flush=True)
                run_cases(workers, phase, output, ["--batch", batch])
                require_gpu()
                break
            except (RuntimeError, subprocess.SubprocessError, ollama.ResponseError, httpx.HTTPError, ConnectionError, TimeoutError) as error:
                print(f"Execution at {workers} workers failed: {error}", flush=True)
                stop_server()
                if not fallback:
                    raise
                workers = fallback.pop(0)
                report["fallback_workers"] = workers
                save_report()
    with Path(f"{destination}-summary.json").open("w", encoding="utf-8") as summary:
        subprocess.run([sys.executable, "score-collection.py", str(destination)], stdout=summary, check=True)
finally:
    stop_server()

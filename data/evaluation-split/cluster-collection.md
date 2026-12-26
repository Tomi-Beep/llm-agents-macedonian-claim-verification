# Run the whole-collection development benchmark

BM25 searches 3,243 evidence records for each claim. The draft, debate and self-revision receive the same shortlist of up to 31 full passages in the same order, and the investigator can change which records it cites each time. The shortlist has a 3,700-token evidence cap. If BM25 misses an accepted evidence set, the runner records the original retrieval result and inserts the missing reference records within both limits. The complete verification shortlist and inserted IDs are saved. The runner records response failures and token counts for each call. Before each call it counts prompt tokens with the matching Qwen tokenizer and checks that the response and chat template fit the configured 8,192-token context. [Development comparison](../../results/collection-development.md)

## Cluster setup

The upload bundle includes the launcher, Python files, Qwen tokenizer, and both development splits. From PowerShell in the project folder, upload it with the same SSH key you used for the pilot.

```powershell
$cluster = Read-Host 'Cluster login (username@host)'
$key = Read-Host 'Full path to your SSH key'
ssh.exe -o IdentitiesOnly=yes -i $key $cluster 'mkdir -p ~/mk-claims-collection'
scp.exe -o IdentitiesOnly=yes -i $key 'archive/tmp/full-collection/cluster-upload.zip' "${cluster}:mk-claims-collection/"
ssh.exe -o IdentitiesOnly=yes -i $key $cluster
```

Once logged in, extract the bundle and start the development job. The launcher uses the existing Ollama binary and model cache in `~/mk-claims-pilot`.

```bash
cd ~/mk-claims-collection
python3 -m zipfile -e cluster-upload.zip .
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-collection.txt
bash -n run-collection.sbatch
sbatch run-collection.sbatch development-iteration top31
```

One allocation first measures 1, 4, 8, 16 and 32 parallel claims on the same 32 cases from development iteration. Ollama is restarted for each level and checked for full GPU residency. The launcher selects the highest completed-claim throughput among the levels with at most one fewer complete case than the best completion count. It then runs the requested phase. Different claims run concurrently, while each claim retains its own draft and revision histories. Calibration results are saved in `results/<phase>-<run-name>-parallelism.json`. The calibration has its own output folder, and the evaluation summary covers the requested phase.

The 480 iteration claims use 15 batches and the 1,020 evaluation claims use 31 batches. Each case searches the same evidence collection. Slurm reserves up to 24 hours, and a single writer saves every completed claim as it finishes. Interrupted batches resume by case ID, including cases that finished out of order. If execution fails at the selected level, the launcher tries smaller tested levels and retains saved cases. Resubmitting the same command reuses calibration results if the inputs, code and GPU hardware match. Each result records the worker count used. Use a different run name for changed prompts, shortlist settings or inputs.

```bash
squeue -u "$USER"
sacct -j JOB_ID --format=JobID,State,ExitCode,Elapsed,Reason
tail -F collection-JOB_ID.log
```

Once the configuration has been chosen using the iteration set, the same launcher runs the **1,020-claim development check** in one job.

```bash
sbatch run-collection.sbatch development-check top31-parallel
```

The launcher writes batch JSON files under `results/<phase>-<run-name>/`, plus a summary next to that directory. Successful stages are saved even when a later response fails. Debate and self-revision run independently after the shared draft. The group-level `scored` count covers claims with all stages completed. Each path and stage also reports its own `scored`, `failed`, and `unscored` counts. `paired_final` compares the results on claims where both final answers were recorded and counts joint-score corrections and regressions from the draft for audited claims. The summary preserves original BM25 retrieval coverage and counts cases where reference evidence was added. The missing-observation cases still require a cross-source review before their labels can be used as final whole-collection ground truth. The publication dataset and held-out claims are outside this development bundle.

Build the input archive from the repository using `python build-collection.py --phase development-iteration --phase development-check --output collection.zip`. The audit uses visible observations only, accepts alternative evidence combinations within the observed source series, and marks conflicts separately. The audited mapping between the two MAKSTAT annual GDP tables requires matching values in their shared years. For manually verified cross-source cases, pass `--reviewed-labels PATH` with a JSON object keyed by case ID. Each entry provides `verdict`, the acceptable `evidence_sets` (empty for insufficient evidence), and a `note` recording the review. Rebuild to a new archive after changing the reference labels.

## Final held-out test

The final study preserves the original BM25 rankings. `audit_collection_references.py` indexes the reported observations in all 3,230 statistical passages and reviews the 13 pilot passages for relevant alternate observations. `prepare-final-collection.py` audits all 2,740 originally insufficient-evidence claims using their stored measure, scope, period and numerical rule. Explicitly equivalent series are checked across sources. The audit also checks supported arithmetic identities for annual GDP levels and population changes, including rounding bounds. A reclassified numerical proof is independently checked against the frozen original source value, which remains outside the model prompt. Other potential proofs and uncertain source equivalences are recorded conservatively. The audit concerns reported numerical observations and the implemented arithmetic identities. More elaborate semantic or numerical derivations would require additional reference review.

The audit found decisive numerical evidence for 34 originally insufficient claims. Another 2,663 have insufficient reported evidence under the audited rules, and 43 have a possible alternate proof or ambiguous source equivalence at collection level. For those 43, the reference is conditional on the supplied evidence. Only 26 of their original BM25 shortlists actually contained a complete unresolved candidate set, so the preparation removes specific records from those sets until they are absent. Sufficient reference evidence is inserted for 50 retrieval misses. The other 8,144 BM25 shortlists remain exactly as ranked within the 3,700-token cap. The original evidence collection, claim texts, prompts and revision sequences are preserved.

The resulting test has 2,754 supported, 2,760 contradicted and 2,706 insufficient-evidence claims. Six claims have known equivalent source records in development and are flagged for a sensitivity comparison. All 8,220 participate in the overall verification score. For an answerable claim, verification requires the correct verdict and sufficient citations. For an insufficient-evidence claim, verification requires the validated insufficient-evidence verdict. The scorer reports the 43 collection-ambiguous cases separately and includes a paired sensitivity comparison without them. [Final reference audit](final-reference-audit.json) · [Per-claim insufficient-evidence audit](final-insufficient-claim-audit.json)

Use the final upload bundle in its own cluster directory. Two jobs use the previously selected 16 workers, with smaller operational fallback levels if necessary. Their case sets are disjoint and their checkpoints are independent.

```bash
sbatch run-collection.sbatch held-out top31 1
sbatch run-collection.sbatch held-out top31 2
```

After both jobs complete, the combined scorer checks the frozen archive hash and requires every held-out claim exactly once. It reports the original scores. To calculate the original and audited scores side by side, run `python3 rescore-held-out.py results` in a project checkout containing the two result directories under `results`. The [held-out report](../../results/research-update.md#held-out-results) describes the seven additional proofs and how to reproduce the local comparison.

```bash
.venv/bin/python score-collection.py results/held-out-top31-part1 results/held-out-top31-part2 --expected-archive collection.zip > results/held-out-top31-summary.json
```

Reproduce the final archive from the repository with `python build-collection.py --output final-audit-input.zip` followed by `python prepare-final-collection.py --input final-audit-input.zip --tokenizer tokenizer.json --output final-audited-collection.zip`. The corrected final cluster bundle stores that archive as `collection.zip`. Use a fresh cluster directory for the corrected bundle so an older submitted job cannot read revised files.

# MAKSTAT statistical verification v1

**5,430 constructed Macedonian claims** grounded in 23 public MAKSTAT tables across 13 topics. The dataset contains 1,810 evidence passages and 1,810 cases per verdict. Those passages cover 1,531 distinct statistical series and use 7,240 table cells, including cells withheld from the model. Figure and year coverage varies by table.

**Извор: Државен завод за статистика (МАКСТАТ).** The State Statistical Office allows reuse of its open data with source attribution. The source titles in the JSON give that attribution and link to each original table. The project constructed the cases from the API snapshot retrieved on 6 December 2026. [MAKSTAT open-data policy](https://www.stat.mk/mk/za-nas/politiki-i-strategii/otvoreni-podatofi/)

| File | Purpose |
| --- | --- |
| `makstat-v1.json` | Full corpus for inspection or analysis. It contains too much evidence for a single run of the current benchmark. |
| `starter.json` | First batch with 36 cases, 12 evidence passages and 11 topics. |
| `batches.zip` | The complete corpus as 163 run-sized JSON files. Each case appears in exactly one batch. |

The original `data/pilot-v1.json` contains the earlier pilot, including its authentic public claims. Keep pilot and MAKSTAT scores separate so readers can distinguish performance on published statements from performance on table-derived tests.

## How the verdicts were assigned

Each evidence passage gives three observations from one fixed table, indicator and category. The cases ask about reported values or compare years. The expected answer follows from the numeric cells:

- `поткрепено` means the number or comparison matches the displayed observations.
- `противречи на доказите` means the displayed observations establish a different number or order. For an incorrect exact-number claim, a value from another year in the same series supplies a plausible alternative.
- `недоволно докази` means a required period is missing from the evidence. The original table has that period. It is held back for the case, and the other passages from the same topic in the batch also omit it. The reference evidence ID identifies the relevant passage, which is insufficient to settle the claim.

The claims and labels come from rules over real figures. The claims use Macedonian prose without naming the publisher. Source names and links are in `sources`. There are no model-assigned verdicts or manual annotations to complete. Missing and nonnumeric cells were excluded. The sample uses at most 144 evidence passages per table to limit domination by the largest tables. Three cases share each evidence passage, and some series appear in more than one time window. Treat results on related cases as dependent. For a future split, keep cases sharing the same series together.

The dataset tests evidence choice and reasoning about published statistics. Its phrasing is templated, and the distributions of labels and topics were shaped by construction. It does not estimate error or misinformation prevalence in public discourse. Insufficient evidence refers to the supplied passages, since the underlying table may settle the claim.

`provenance.json` inside the archive contains the exact API endpoints and queries, original cell coordinates and values, comparison rules and batch counts. It includes withheld values for auditing. Feed the benchmark only the `pilot-v1.json` inside the chosen batch.

## Run with the existing benchmark

The benchmark reads `data/pilot-v1.json` and includes that file's entire evidence catalogue in every prompt. Run one batch at a time by copying its JSON to that path in a separate copy of the project. Keep the original pilot file and results in their current folder. Each archive batch already uses the expected relative filename. Create a `results` folder in the run directory if it is missing.

The largest batch catalogue is 3,900 UTF-8 bytes; the largest batch contains 42 cases. The files and labels were checked offline, and model behavior on them has yet to be measured. Start with `starter.json`, copied as `data/pilot-v1.json`, when the current cluster run finishes. It uses 468 model calls. Save each batch's results before running another in the same folder.

If you ran the older wording, use a new results folder for this wording revision. Case IDs are shared across versions, so the Colab loop will otherwise skip any batch that already has a saved result.

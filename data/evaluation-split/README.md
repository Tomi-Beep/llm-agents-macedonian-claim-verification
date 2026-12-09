# Development and held-out splits

The benchmark has **1,500 development claims** and **8,220 held-out claims**. The 30 reviewed pilot claims count toward the development totals. The 18 published Macedonian claims are outside this benchmark pending review.

| Split | MAKSTAT | Eurostat | Reviewed pilot | Total |
| --- | ---: | ---: | ---: | ---: |
| [Development iteration](development-iteration.zip) | 234 | 216 | 30 | 480 |
| [Development check](development-check.zip) | 588 | 432 | 0 | 1,020 |
| [Held-out test](held-out.zip) | 4,608 | 3,612 | 0 | 8,220 |

Use the 480 iteration claims to compare prompts and settings on identical inputs. Use the 1,020 development-check claims to evaluate the chosen configuration on fresh inputs. Run the held-out test after fixing the model, prompts, parameters, and retry rules. The three archives contain the same `sources`, `evidence`, and `cases` fields as the existing benchmark batches.

All 186 previously benchmarked claims are in development iteration. The pilot and the four statistical batches already run retain their original evidence catalogues. Remaining claims are grouped using source provenance. MAKSTAT uses the source table and statistical scope. Eurostat uses the source table and every statistical dimension except time. Every claim associated with a passage or series goes into the same phase. The rebuilt catalogues preserve the original size limits and the rules for withheld observations. The split also reserves likely overlaps with the pilot’s GDP, waste, and labour evidence. Identical claim and evidence text does not cross phases. Equivalent series published under different tables or by different agencies may still overlap.

Extract the archive for the phase you are running and pass each batch's JSON file to the existing runner. Give each run its own output filename. For example, after extracting `development-iteration.zip` into `iteration`, one of its batches runs as follows.

```sh
python run-benchmark.py --dataset iteration/makstat-original-batch-001/data/pilot-v1.json --output results/iteration-makstat-batch-001.json
```

The [manifest](manifest.json) lists each batch and the verdict counts by dataset. Run `python data/evaluation-split/build.py` from the project folder to regenerate the archives from the reviewed pilot and the two original batch archives with seed `2031`.

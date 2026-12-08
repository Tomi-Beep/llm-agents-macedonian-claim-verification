# Kaggle throughput run, version 3

The [current benchmark report](research-update.md) includes a completed result for each of the 156 claims. This page documents the first run and its timing.

Kaggle run `379384251` attempted 156 claims from two MAKSTAT batches and two Eurostat batches. Ollama ran `qwen3:4b-instruct-2507-q4_K_M` on two Tesla T4 GPUs. The model digest was `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. [Saved Kaggle output](https://www.kaggle.com/code/tomibogoeski/two-t4-throughput/output)

## Accuracy and coverage

The notebook scored a claim only after the draft, all three debate rounds, and all six self-revisions completed. The verdict and evidence columns use those same scored claims as their denominator. A selected evidence ID counts as correct if it appears in the case's reference evidence IDs.

| Dataset | Attempted | Scored | Response failures | Draft verdict | Debate round 3 verdict | Self-revision 6 verdict | Evidence correct at each of those stages |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MAKSTAT | 72 | 39 | 33 | 31/39 | 35/39 | 35/39 | 39/39 |
| Eurostat | 84 | 47 | 37 | 34/47 | 45/47 | 45/47 | 47/47 |
| **Combined** | **156** | **86** | **70** | **65/86** | **80/86** | **80/86** | **86/86** |

Coverage was 55.1%. Among complete cases, verdict accuracy increased from 75.6% at the draft to 93.0% at both final stages. A case-by-case comparison showed that both conditions corrected the same 15 draft errors, preserved all 65 correct draft verdicts, and left the same six draft errors unresolved. Their final verdicts and evidence IDs were identical on all 86 scored cases. Across all attempted claims, 80 of 156 (51.3%) returned a complete run with a correct final verdict under each revision condition.

Completion varied sharply by reference verdict. Failures affected 47 of 52 insufficient-evidence claims, 12 of 52 supported claims, and 11 of 52 contradicted claims. The four-batch sample and the uneven coverage limit what these figures say about either full corpus.

| Additional calls after the draft | Debate verdicts correct | Self-revision verdicts correct |
| ---: | ---: | ---: |
| 2 | 74/86 | 78/86 |
| 4 | 79/86 | 80/86 |
| 6 | 80/86 | 80/86 |

One case selected a non-reference evidence ID after debate round one. At the other checkpoints in this table, both conditions selected reference evidence for all 86 scored claims.

## Timing and response failures

| Measure | Time |
| --- | ---: |
| Total Kaggle run | 2,994.6 s |
| Setup reported by notebook | 190.2 s |
| Benchmark wall time | 2,787.9 s |
| Mean time per completed claim on its worker | 52.8 s |
| Mean time per failed claim on its worker | 11.6 s |

The combined throughput was about 201 attempted claims per hour. A straight extrapolation to 9,690 claims gives about 48 GPU-session hours with two T4s, excluding setup and queueing. Failed attempts ended sooner than complete attempts. If every claim took the observed average time for completed claims, the same back-of-the-envelope estimate would be about 71 hours with both workers continuously busy. Measure the revised runner before using either estimate to budget compute.

The four case files record 67 `Unterminated string` errors and three `Expecting ',' delimiter` errors. This run limited each response to 256 generated tokens, so hitting that limit is a plausible cause. The saved responses record the parser error, and the generation termination reason is unavailable for this run.

The repository contains the [four original case files and timing summary](kaggle-v3/). Each completed row includes the draft, skeptic feedback, both sequences of revisions, and the per-stage scores. Each failed row records the input case, parser error, and elapsed time. [Kaggle logs](https://www.kaggle.com/code/tomibogoeski/two-t4-throughput/log)

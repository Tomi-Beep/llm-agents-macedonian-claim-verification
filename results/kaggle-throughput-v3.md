# Kaggle throughput run, version 3

Kaggle run `379384251` attempted 156 claims from two MAKSTAT batches and two Eurostat batches. Ollama ran `qwen3:4b-instruct-2507-q4_K_M` on two Tesla T4 GPUs. The model digest was `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. [Saved Kaggle output](https://www.kaggle.com/code/tomibogoeski/two-t4-throughput/output)

## Accuracy and coverage

The notebook scored a claim only after the draft, all three debate rounds, and all six self-revisions completed. The verdict and evidence columns use those same scored claims as their denominator. A selected evidence ID counts as correct if it appears in the case's reference evidence IDs.

| Dataset | Attempted | Scored | Response failures | Draft verdict | Debate round 3 verdict | Self-revision 6 verdict | Evidence correct at each of those stages |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MAKSTAT | 72 | 39 | 33 | 31/39 | 35/39 | 35/39 | 39/39 |
| Eurostat | 84 | 47 | 37 | 34/47 | 45/47 | 45/47 | 47/47 |
| **Combined** | **156** | **86** | **70** | **65/86** | **80/86** | **80/86** | **86/86** |

Coverage was 55.1%. Among complete cases, verdict accuracy increased from 75.6% at the draft to 93.0% at both final stages. The two final stages tied on aggregate, which leaves open whether they got the same individual claims right. Across all attempted claims, 80 of 156 (51.3%) returned a complete run with a correct final verdict under each revision condition. The four-batch sample and the missing results limit what these figures say about either full corpus.

## Timing and response failures

| Measure | Time |
| --- | ---: |
| Total Kaggle run | 2,994.6 s |
| Setup reported by notebook | 190.2 s |
| Benchmark wall time | 2,787.9 s |
| Mean time per completed claim on its worker | 52.8 s |
| Mean time per failed claim on its worker | 11.6 s |

The combined throughput was about 201 attempted claims per hour. A straight extrapolation to 9,690 claims gives about 48 GPU-session hours with two T4s, excluding setup and queueing. Failed attempts ended sooner than complete attempts, so that projection assumes a comparable failure rate and mix of cases.

The visible worker log previews contain 47 instances of `Unterminated string` and two instances of `Expecting ',' delimiter`. The previews are truncated. The benchmark limits each response to 256 generated tokens, so reaching that cap is a plausible explanation for incomplete JSON. The inspected logs establish parse errors and leave the termination reason unconfirmed. A focused rerun of failed cases that captures the response termination reason would test that explanation before scaling up.

The case files are saved with Kaggle output under `benchmark-results/ef85921207cb2a14/`. This report uses the [timing summary](kaggle-v3/timing-summary.json) and the worker log previews. [Kaggle logs](https://www.kaggle.com/code/tomibogoeski/two-t4-throughput/log)

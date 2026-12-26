# Does Skeptic Feedback Improve Macedonian Claim Verification?

[Study and results](results/research-update.md) · [Benchmark data](data/README.md) · [Reproduce the scores](#reproduce-the-scores) · [Cite the benchmark](#citation)

A language model can find the right table and still use the wrong year. We study whether a **skeptic** can catch errors like this when an investigator already has the chance to reread the same evidence. The benchmark uses Macedonian claims built from official MAKSTAT and Eurostat statistics. This repository contains the data, model prompts, saved answers, and scoring code.

## A benchmark example

> Во 2014 година уделот на обновливата енергија за греење и ладење во Северна Македонија изнесувал 31,762 %.

The claim gives North Macedonia’s renewable-energy share for heating and cooling as **31.762% in 2014**. The supplied passage gives that value for **2013**.

| 2012 | 2013 | 2014 | 2015 |
| ---: | ---: | --- | ---: |
| 29.595% | 31.762% | Omitted | 34.474% |

The expected verdict is **insufficient evidence**. The passage covers the right statistic, but it leaves the claim about 2014 unresolved. This is case `eu-nrg-ind-ren-007-3` in the [Eurostat dataset](data/eurostat/eurostat-v1.json).

## What we compare

BM25 initially ranks the passages for each claim. Both workflows start from the same draft and receive the same evidence shortlist throughout. Both use Qwen3-4B-Instruct-2507 and six planned calls after the draft.

```mermaid
flowchart LR
    E["Claim and evidence shortlist"] --> D["Shared investigator draft"]
    D --> B["Debate"]
    D --> S["Self-revision"]
    B -->|Three reviews and three revisions| V["Final answers"]
    S -->|Six investigator revisions| V
```

For an answerable claim, **verification accuracy** requires the correct verdict and citations covering a sufficient evidence set. For an insufficient-evidence claim, it requires the correct abstention. The [held-out protocol](data/evaluation-split/cluster-collection.md#final-held-out-test) explains how we prepared the shortlists, including the cases where we supplied missing reference evidence.

## Results

The held-out run attempted **8,220 claims**. The main comparison uses **8,148 paired claims** after excluding incomplete cases and cases with ambiguous reference evidence.

| Measure | Shared draft | Debate | Self-revision |
| --- | ---: | ---: | ---: |
| Verification accuracy, original scoring | 84.35% | **91.32%** | 88.23% |
| Verification accuracy, audited scoring | 84.43% | **91.34%** | 88.28% |
| Abstention recall on insufficient-evidence claims | 69.98% | **88.56%** | 78.59% |
| False-abstention rate on answerable claims | 1.11% | 2.15% | **1.07%** |

Under the audited rule, debate verified **249 more claims** than self-revision. It correctly abstained on **265 more** insufficient-evidence claims and verified **16 fewer** answerable claims. Debate’s advantage plateaued early, with one round scoring **90.93%** under the audited rule.

The benchmark also has shortcuts. A numeric rule using the first retrieved passage scored **98.77%** on Eurostat, compared with **92.44%** for debate. The same rule scored **81.67%** on MAKSTAT, compared with **90.46%** for debate. The study measures verification against supplied evidence for constructed statistical claims. Performance on naturally occurring Macedonian claims remains an open question.

[Detailed results](results/research-update.md#held-out-results) · [Original scores](results/held-out-original.json) · [Audited scores and intermediate rounds](results/held-out-rescoring.json)

## Data and research artifacts

| Split | MAKSTAT | Eurostat | Reviewed pilot | Total |
| --- | ---: | ---: | ---: | ---: |
| [Development iteration](data/evaluation-split/development-iteration.zip) | 234 | 216 | 30 | 480 |
| [Development check](data/evaluation-split/development-check.zip) | 588 | 432 | 0 | 1,020 |
| [Held-out test](data/evaluation-split/held-out.zip) | 4,608 | 3,612 | 0 | 8,220 |
| **Total** | **5,430** | **4,260** | **30** | **9,720** |

Every statistical claim is in Macedonian. The underlying figures come from **23 MAKSTAT tables** and **19 Eurostat tables**. The [dataset guide](data/README.md) explains the record format, the individual data sources, and the separate 18-claim collection of published Macedonian statements that sits outside these splits.

| Artifact | What it contains |
| --- | --- |
| [Final held-out inputs](data/evaluation-split/final-audited-collection.zip) | The frozen evidence catalogue, reference verdicts, and input shortlists |
| [Raw model answers](results/held-out-answers.zip) | 228 saved result batches from the two held-out jobs |
| [Per-answer scoring](results/held-out-comparison.zip) and [citation-audit changes](results/held-out-changes.csv) | Original and audited credit for each saved answer, with the changes isolated in a separate CSV |
| [Model and prompts](claim_verification.py), [retrieval](collection_retrieval.py), and [collection runner](run-collection.py) | The behavior of both revision workflows and how they receive their evidence |
| [Dataset rebuild](dataset-reproduction/README.md) | Frozen source data, generators, and checksum verification |

## Reproduce the scores

With Python 3.10 or newer, run these commands from the repository root. They rescore the saved answers without running the model.

```sh
python -m zipfile -e results/held-out-answers.zip archive/final-cluster-results/results
python rescore-held-out.py
```

The scorer recalculates and checks the original scores, applies the citation audit, and writes the per-answer comparison to `archive/final-cluster-results/rescored-answers.csv`. See the [reproduction notes](results/research-update.md#reproduce-the-comparison) for the original scorer and how to reproduce the reported sample.

### Run a small pilot

With Ollama installed and running, try two cases from the reviewed pilot.

```sh
python -m pip install -r requirements.txt
ollama pull qwen3:4b-instruct-2507-q4_K_M
python run-benchmark.py --limit 2
```

The runner saves its answers and any response failures to `results/pilot-results.json`. Omit `--limit` for all 30 pilot cases, or use `--dataset` and `--output` to run a released batch and keep its results separately. The [Kaggle pilot notebook](kaggle/claim-verification-kaggle.ipynb) provides another entry point. To rerun the full held-out experiment, use the [cluster runbook](data/evaluation-split/cluster-collection.md).

## Citation

If you use the benchmark or code, cite this research artifact.

```bibtex
@misc{bogoeski2026macedonianclaimverification,
  author = {Bogoeski, Tomi},
  title = {Macedonian Claim Verification Benchmark},
  year = {2026},
  howpublished = {GitHub repository},
  url = {https://github.com/Tomi-Beep/llm-agents-macedonian-claim-verification}
}
```

Retain the original MAKSTAT and Eurostat source attribution when reusing the data. The source links and reuse information are in the [dataset guide](data/README.md).

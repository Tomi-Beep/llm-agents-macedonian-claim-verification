# Research update

## Research question

When an LLM verifies a Macedonian claim against a fixed catalogue of evidence, does feedback from a skeptic improve evidence selection and verdict accuracy compared with giving the investigator the same number of extra model calls to revise its own answer?

The investigator cites evidence and returns one of three verdicts, supported, contradicted or insufficient evidence. Both paths start from the same draft. Debate runs three rounds of skeptic feedback followed by an investigator revision. Self-revision runs six investigator turns from the draft. Every investigator turn can change the evidence choice and verdict. Both paths see the same evidence and have six planned calls after the draft. Token use can differ.

The benchmark includes 30 reviewed pilot claims and 9,690 Macedonian-language claims generated from published MAKSTAT and Eurostat figures. All 30 pilot claims are part of development. The additional set of 18 published Macedonian claims is outside the benchmark pending review. [Dataset construction and reproduction](../dataset-reproduction/README.md)

## Held-out results

**Debate verified 249 more claims than self-revision under the audited rule.** It correctly identified 265 more claims with insufficient evidence. Self-revision verified 16 more claims where the supplied evidence could settle the question. The original rule gave debate a 252-claim lead.

Both jobs ran Qwen3 4B Instruct 2507 (Q4_K_M). BM25 searched 3,243 records once per claim. All rounds received the same shortlist of up to 31 passages. Preparation added sufficient evidence on 50 retrieval misses and removed records from 26 shortlists with unresolved alternative proofs. The comparison measures verification with the supplied passages. [Evidence preparation](../data/evaluation-split/cluster-collection.md#final-held-out-test)

Of 8,220 attempted claims, 8,191 had all three answers for the comparison. We excluded the 43 claims with ambiguous evidence elsewhere in the collection, leaving **8,148 paired claims**. The 29 incomplete cases have 100 missing stage answers. We rescored all 82,100 saved investigator answers from both jobs, including intermediate rounds.

| Verification on the same 8,148 claims | First draft | Three debate rounds | Six self-revisions |
| --- | ---: | ---: | ---: |
| Original references | 6,873 (84.35%) | **7,441 (91.32%)** | 7,189 (88.23%) |
| Audited references | 6,879 (84.43%) | **7,442 (91.34%)** | 7,193 (88.28%) |
| Audited references, exact citation sets | 6,411 (78.68%) | **7,250 (88.98%)** | 7,003 (85.95%) |

The original and audited rules require the right verdict and every ID in at least one sufficient evidence set for an answerable claim. Both allow extra IDs. The exact-set check requires the submitted IDs to equal one accepted set. For insufficient evidence, all three rules score the verdict alone. The automatic score leaves explanation quality ungraded.

### What changed in the audit

The original test used frozen references. After inspecting rejected answers, we added seven alternative proofs to a separate scoring pass. The same additions apply to all methods and stages. This post-test analysis recovered **38 answers** across the ten stages, including six drafts, one final debate answer and four final self-revisions. The original results remain the baseline for comparison.

| Claim | Additional sufficient evidence | Reason |
| --- | --- | --- |
| `eu-tour-occ-arnat-056-3` | `eu-tour-occ-arnat-032` | Hotel arrivals alone exceeded the claimed total for all accommodation. |
| `ms-23-002-1` | `ms-23-034` | Total waste was below the claimed amount of non-hazardous waste. |
| `ms-10-017-2` | `ms-10-021` **and** `ms-10-033` | The two investor categories sum to 648 permits, contradicting 1,180. |
| `ms-02-014-2`, `ms-02-026-3`, `ms-02-050-1` | `ms-02-057`, `ms-02-059`, `ms-02-054` respectively | The 2022 figures at previous-year prices equal the figures expressed at 2021 reference prices. |
| `ms-02-058-2` | `ms-02-037` | In the reference year itself, the reference-year and current-price figures agree. |

Two teacher-count claims retain the original references because the alternate series uses school years and differs by two teachers. All 34 claims requiring numerical reconstruction still received zero joint credit under both rules. One could be resolved by a volume index alone, but no response cited that index for that claim.

### What drove the difference?

| Measure | N | Draft | Debate | Self-revision |
| --- | ---: | ---: | ---: | ---: |
| Verdict accuracy, both rules | 8,148 | 86.35% | **92.66%** | 89.74% |
| Evidence coverage, original | 5,490 | 95.26% | 95.96% | **96.48%** |
| Evidence coverage, audited | 5,490 | 95.37% | 95.97% | **96.56%** |
| Answerable verification, original | 5,490 | 91.31% | 92.66% | **92.90%** |
| Answerable verification, audited | 5,490 | 91.42% | 92.68% | **92.97%** |
| Insufficient-evidence verdict, both rules | 2,658 | 69.98% | **88.56%** | 78.59% |

Evidence coverage asks whether the citations include a sufficient set, independently of the verdict. A correct score can coexist with a misleading explanation. For example, all three methods correctly contradicted `eu-demo-gind-020-3` and cited Serbia’s population record, yet their explanations denied that the record gave a 2025 figure. It explicitly reported 6,567,783. A blinded review of a random sample would be needed to estimate how often explanations misrepresent the passages.

### Progress by stage

| Investigator answer | Original verification | Audited verification | Answers gaining credit |
| --- | ---: | ---: | ---: |
| Draft | 84.35% | 84.43% | 6 |
| Debate 1 | 90.91% | 90.93% | 2 |
| Debate 2 | 91.27% | 91.30% | 2 |
| Debate 3 | 91.32% | 91.34% | 1 |
| Self-revision 1 | 87.41% | 87.46% | 4 |
| Self-revision 2 | 87.84% | 87.90% | 5 |
| Self-revision 3 | 88.16% | 88.22% | 5 |
| Self-revision 4 | 88.13% | 88.18% | 4 |
| Self-revision 5 | 88.18% | 88.24% | 5 |
| Self-revision 6 | 88.23% | 88.28% | 4 |

One debate round used two additional calls and already exceeded the final six-call self-revision score under both rules. On the audited scores, the second and third rounds together added 33 net correct answers.

### Sensitivity to evidence context and missing answers

| Comparison | N | Draft | Debate | Self-revision |
| --- | ---: | ---: | ---: | ---: |
| Original, excluding passages with missing context | 8,074 | 84.27% | **91.35%** | 88.21% |
| Audited, excluding passages with missing context | 8,074 | 84.34% | **91.37%** | 88.26% |
| Original, all attempts with missing answers counted wrong | 8,220 | 84.22% | **91.02%** | 88.10% |
| Audited, all attempts with missing answers counted wrong | 8,220 | 84.29% | **91.03%** | 88.15% |

The context check removes the same 74 answerable claims for every method, including those a method missed. The passages omit the survey quarter and denominator (58), the area unit (10), or the cargo type (6). The stricter citation check separately tests how much extra citations matter. Additional citations may supply context, so an exact-set penalty is a sensitivity check.

### Reproduce the comparison

The [original cluster summary](held-out-original.json) preserves the scores before the audit. The [side-by-side stage totals](held-out-rescoring.json) include all three rules. Browse the [38 changes](held-out-changes.csv) or download the [full per-answer comparison](held-out-comparison.zip).

From a checkout of the repository, run these commands with Python 3.10 or newer. They use only the standard library and the [228 raw JSON batches](held-out-answers.zip). The [frozen test input](../data/evaluation-split/final-audited-collection.zip) contains the original evidence passages and shortlists.

```sh
python -m zipfile -e results/held-out-answers.zip archive/final-cluster-results/results
python rescore-held-out.py
```

To regenerate the original cluster summary separately, run the [original scorer](../score-collection.py) from the same directory after extracting the batches.

```sh
python score-collection.py archive/final-cluster-results/results/held-out-top31-part1 archive/final-cluster-results/results/held-out-top31-part2 --expected-archive data/evaluation-split/final-audited-collection.zip
```

The script recalculates each original score from the saved answer and checks it against the stored result. It writes the comparison to `rescored-answers.csv` beside the input directory. Filter for `primary=True` and one stage to reproduce the main table. Filter for differing `original` and `audited` values to inspect each change. Missing answers have no CSV row. The all-attempts comparison divides each stage's correct count by 8,220. The JSON reports the number of available answers separately at every stage.

## Preliminary benchmark results

All **156 statistical claims** from the first two batches of MAKSTAT and Eurostat and all **30 reviewed pilot claims** contribute one complete result each. The table reports exact verdict matches against the dataset labels.

| Dataset | Claims scored | Draft | Three debate rounds | Six self-revisions |
| --- | ---: | ---: | ---: | ---: |
| MAKSTAT | 72 | 49/72 | 55/72 | 55/72 |
| Eurostat | 84 | 58/84 | 76/84 | 73/84 |
| **Statistical sample** | **156** | **107/156 (68.6%)** | **131/156 (84.0%)** | **128/156 (82.1%)** |
| Reviewed pilot | 30 | 29/30 | 30/30 | 30/30 |
| **All claims** | **186** | **136/186 (73.1%)** | **161/186 (86.6%)** | **158/186 (84.9%)** |

Debate scored three more verdicts correctly than self-revision in the Eurostat sample. The two methods tied on MAKSTAT and the reviewed pilot. Evidence selection was correct on 184 of 186 drafts and on all 186 claims at both final stages. The four statistical batches make this a preliminary comparison.

The scores combine completed responses across three Kaggle runs with the same Qwen model and the original evidence catalogues. Each claim uses its first complete result. The first run supplied 86 results, the structured-response rerun supplied 98, and the 2,048-token retry test supplied the last two. The runs used different response settings. [Original outputs](kaggle-v3/) · [Structured-response rerun](kaggle-complete/rerun-1024/) · [Final two cases](kaggle-complete/rerun-2048/)

Run `python results/kaggle-complete/score.py` from the project folder to regenerate the scores from the original JSON files. It matches case IDs to the original datasets, recomputes evidence and verdict matches, and verifies every recorded stage. The generated JSON includes all ten scored stages and the source run for each claim. [Scoring code](kaggle-complete/score.py) · [Complete scores](kaggle-complete/scores.json)

The 100-claim rerun took 58 minutes and 24 seconds on two T4 GPUs, including setup. [Rerun timings](kaggle-complete/rerun-1024/timing-summary.json)

## Related work

- Du et al. found gains in reasoning and factuality from multi-round debate in their tasks (ICML 2024). [Improving Factuality and Reasoning in Language Models through Multiagent Debate](https://proceedings.mlr.press/v235/du24e.html)
- Smit et al. found that debate did not reliably outperform alternatives such as self-consistency and ensembling, and that tuning the debate protocol mattered (ICML 2024). [Should we be going MAD? A Look at Multi-Agent Debate Strategies for LLMs](https://proceedings.mlr.press/v235/smit24a.html)
- Becker et al. documented how longer debates can drift from the task, with weak feedback and lack of progress among the common causes (Findings of EACL 2026). [Stay Focused: Problem Drift in Multi-Agent Debate](https://aclanthology.org/2026.findings-eacl.268/)
- He et al. reported gains in claim verification with opposing debaters and a trained moderator (The Web Conference 2026). Their setup addresses complex evidence and uses a different protocol from the investigator–skeptic comparison here. [Debating Truth: Debate-driven Claim Verification with Multiple Large Language Model Agents](https://arxiv.org/abs/2507.19090)
- Choi, Zhu, and Li attributed most observed gains to majority voting across seven benchmarks, while finding that interventions to help agents resolve disagreements could improve debate (NeurIPS 2025). [Debate or Vote: Which Yields Better Decisions in Multi-Agent Large Language Models?](https://proceedings.neurips.cc/paper_files/paper/2025/hash/934252acd87f254d5d4672fbde283bd2-Abstract-Conference.html)
- Huang et al. found that intrinsic self-correction can fail or degrade reasoning (ICLR 2024). In this project, the investigator can recheck the supplied evidence each time, which makes the self-revision baseline a separate empirical question. [Large Language Models Cannot Self-Correct Reasoning Yet](https://proceedings.iclr.cc/paper_files/paper/2024/hash/8b4add8b0aa8749d80a34ca5d941c355-Abstract-Conference.html)

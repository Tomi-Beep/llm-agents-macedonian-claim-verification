# Research update

## Research question

When an LLM verifies a Macedonian claim against a fixed catalogue of evidence, does feedback from a skeptic improve evidence selection and verdict accuracy compared with giving the investigator the same number of extra model calls to revise its own answer?

The investigator selects an evidence passage and returns one of three verdicts: supported, contradicted, or insufficient evidence. Both conditions start from an identical draft. Debate runs three rounds of skeptic feedback followed by an investigator revision. Self-revision runs six investigator turns from the draft. Every investigator turn can change the evidence choice and verdict. The model sees the same catalogue in both conditions, and the reference evidence IDs and verdicts are used for scoring. Both conditions have six planned calls after the draft. Token use can differ.

The benchmark includes 30 reviewed pilot claims and 9,690 Macedonian-language claims generated from published MAKSTAT and Eurostat figures. All 30 pilot claims are part of development. The additional set of 18 published Macedonian claims is outside the benchmark pending review. [Dataset construction and reproduction](../dataset-reproduction/README.md)

## Benchmark results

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

## Next steps

1. Run the **480-claim development iteration** using the current configuration as the baseline. If prompts or model settings change, compare them on the same claims and evidence catalogues. Record verdict accuracy, evidence-selection accuracy, response failures, and runtime. [Development iteration archive](../data/evaluation-split/development-iteration.zip)
2. Run the chosen configuration on the **1,020-claim development check** to see how it performs on fresh claims before freezing the setup. Together, the two phases cover 1,500 development claims. [Development check archive](../data/evaluation-split/development-check.zip)
3. Run the final benchmark on the **8,220 held-out claims** after freezing the model, prompts, settings, and retry rules. [Split guide and test archive](../data/evaluation-split/README.md)

## Related work

- Du et al. found gains in reasoning and factuality from multi-round debate in their tasks (ICML 2024). [Improving Factuality and Reasoning in Language Models through Multiagent Debate](https://proceedings.mlr.press/v235/du24e.html)
- Smit et al. found that debate did not reliably outperform alternatives such as self-consistency and ensembling, and that tuning the debate protocol mattered (ICML 2024). [Should we be going MAD? A Look at Multi-Agent Debate Strategies for LLMs](https://proceedings.mlr.press/v235/smit24a.html)
- Becker et al. documented how longer debates can drift from the task, with weak feedback and lack of progress among the common causes (Findings of EACL 2026). [Stay Focused: Problem Drift in Multi-Agent Debate](https://aclanthology.org/2026.findings-eacl.268/)
- He et al. reported gains in claim verification with opposing debaters and a trained moderator (The Web Conference 2026). Their setup addresses complex evidence and uses a different protocol from the investigator–skeptic comparison here. [Debating Truth: Debate-driven Claim Verification with Multiple Large Language Model Agents](https://arxiv.org/abs/2507.19090)
- Choi, Zhu, and Li attributed most observed gains to majority voting across seven benchmarks, while finding that interventions to help agents resolve disagreements could improve debate (NeurIPS 2025). [Debate or Vote: Which Yields Better Decisions in Multi-Agent Large Language Models?](https://proceedings.neurips.cc/paper_files/paper/2025/hash/934252acd87f254d5d4672fbde283bd2-Abstract-Conference.html)
- Huang et al. found that intrinsic self-correction can fail or degrade reasoning (ICLR 2024). In this project, the investigator can recheck the supplied evidence each time, which makes the self-revision baseline a separate empirical question. [Large Language Models Cannot Self-Correct Reasoning Yet](https://proceedings.iclr.cc/paper_files/paper/2024/hash/8b4add8b0aa8749d80a34ca5d941c355-Abstract-Conference.html)

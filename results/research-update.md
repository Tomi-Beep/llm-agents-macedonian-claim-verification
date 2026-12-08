# Research update

## Research question

When an LLM verifies a Macedonian claim against a fixed catalogue of evidence, does feedback from a skeptic improve evidence selection and verdict accuracy compared with giving the investigator the same number of extra model calls to revise its own answer?

The investigator selects an evidence passage and returns one of three verdicts: supported, contradicted, or insufficient evidence. Both conditions start from an identical draft. Debate runs three rounds of skeptic feedback followed by an investigator revision. Self-revision runs six investigator turns from the draft. Every investigator turn can change the evidence choice and verdict. The model sees the same catalogue in both conditions, and the reference evidence IDs and verdicts are used for scoring. Both conditions have six planned calls after the draft. Token use can differ.

The [data](../data/README.md) include a 30-case reviewed pilot, 18 claims drawn from public Macedonian coverage and discussions, and 9,690 Macedonian-language claims generated from published MAKSTAT and Eurostat figures. The statistical corpora give scale and reproducible labels. The published cases provide a separate check on naturally occurring claims. [Dataset construction and reproduction](../dataset-reproduction/README.md)

## Preliminary results

The two-T4 Kaggle run attempted 156 claims from the first two batches of each statistical corpus. **86 completed all stages** and **70 failed response parsing or validation**. The table reports correct verdicts among the same completed cases in each row.

| Dataset | Complete / attempted | Draft | Three debate rounds | Six self-revisions |
| --- | ---: | ---: | ---: | ---: |
| MAKSTAT | 39/72 | 31/39 | 35/39 | 35/39 |
| Eurostat | 47/84 | 34/47 | 45/47 | 45/47 |
| **Combined** | **86/156** | **65/86 (75.6%)** | **80/86 (93.0%)** | **80/86 (93.0%)** |

Both conditions corrected the same 15 draft errors and preserved all 65 correct draft answers. Their final verdict and evidence ID matched on every scored claim. Coverage was 55.1%, and failures were concentrated in cases labeled insufficient evidence (47 of 52). That imbalance limits what these scores say about the full corpora. See the [Kaggle case outputs](kaggle-v3/), the [earlier two-case census output](colab-pilot-two-cases.json), and the [timing and failure analysis](kaggle-throughput-v3.md).

The run took about 50 minutes. Its rate implies roughly 48 hours on two T4s for both full corpora under the same run conditions. Failed cases stopped early, so the estimate depends on the failure rate. The table above comes from the earlier code. Full-corpus timing and performance with the revised code are open questions.

The revised code uses structured responses, allows more output tokens, and records any case still failing after a retry. A local replay with the same model and original evidence batch completed all 13 calls for MAKSTAT case `ms-10-011-1`, which previously failed in Kaggle. Both revision paths corrected its initial verdict. This verifies the full path on one case. GPU throughput and coverage across the 156-case sample still need measuring with the revision. [Replay output](response-fix-smoke.json)

## Related work

- Du et al. found gains in reasoning and factuality from multi-round debate in their tasks (ICML 2024). [Improving Factuality and Reasoning in Language Models through Multiagent Debate](https://proceedings.mlr.press/v235/du24e.html)
- Smit et al. found that debate did not reliably outperform alternatives such as self-consistency and ensembling, and that tuning the debate protocol mattered (ICML 2024). [Should we be going MAD? A Look at Multi-Agent Debate Strategies for LLMs](https://proceedings.mlr.press/v235/smit24a.html)
- Becker et al. documented how longer debates can drift from the task, with weak feedback and lack of progress among the common causes (Findings of EACL 2026). [Stay Focused: Problem Drift in Multi-Agent Debate](https://aclanthology.org/2026.findings-eacl.268/)
- He et al. reported gains in claim verification with opposing debaters and a trained moderator (The Web Conference 2026). Their setup addresses complex evidence and uses a different protocol from the investigator–skeptic comparison here. [Debating Truth: Debate-driven Claim Verification with Multiple Large Language Model Agents](https://arxiv.org/abs/2507.19090)
- Choi, Zhu, and Li attributed most observed gains to majority voting across seven benchmarks, while finding that interventions to help agents resolve disagreements could improve debate (NeurIPS 2025). [Debate or Vote: Which Yields Better Decisions in Multi-Agent Large Language Models?](https://proceedings.neurips.cc/paper_files/paper/2025/hash/934252acd87f254d5d4672fbde283bd2-Abstract-Conference.html)
- Huang et al. found that intrinsic self-correction can fail or degrade reasoning (ICLR 2024). In this project, the investigator can recheck the supplied evidence each time, which makes the self-revision baseline a separate empirical question. [Large Language Models Cannot Self-Correct Reasoning Yet](https://proceedings.iclr.cc/paper_files/paper/2024/hash/8b4add8b0aa8749d80a34ca5d941c355-Abstract-Conference.html)

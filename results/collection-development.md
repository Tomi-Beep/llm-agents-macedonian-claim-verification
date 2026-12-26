# Whole-collection development evaluation

Each claim searches all **3,243 records** in the frozen collection. The 480-claim iteration set includes 300 statistical claims with sufficient evidence verified in the source series, 150 statistical claims with a missing observation in that series, and 30 pilot claims reviewed in their original context.

## Retrieval results

The retrieval score counts a claim when its shortlist contains a complete accepted evidence set. The denominator is 300 source-audited statistical claims.

| Maximum shortlist size | Original Kaggle references | References including the reviewed MAKSTAT GDP equivalence |
| ---: | ---: | ---: |
| 5 | 259/300 | 261/300 |
| 10 | 285/300 | 287/300 |
| 20 | 293/300 | 296/300 |

The equivalence links the annual GDP totals in two MAKSTAT tables. The build checks they use the same unit and have matching values in all shared visible years. Eight development claims gained alternative sufficient citation sets. No verdicts changed. The original Kaggle figures were calculated before this reference update. The revised figures were recalculated directly from the archived corpus and audit. [Build and reference audit](../build-collection.py)

The audit pools visible observations across records of the same source series and the reviewed GDP mapping. A case unresolved in its source series retains provisional status until equivalent records elsewhere in the collection have been reviewed. The scorer keeps this group separate and records a shortlist miss when an accepted evidence set exists and the ranking misses it. [Scoring](../score-collection.py)

## GPU evaluation

Kaggle ran both settings on the same 12 fresh statistical claims, balanced by provider and reference verdict. All 24 runs finished on two Tesla T4 GPUs. Both shortlists retained their full size on every tested claim. The prompt counts are the maxima Ollama reported across draft, skeptic and revision calls. [Kaggle run](https://www.kaggle.com/code/tomibogoeski/full-collection-development/log?scriptVersionId=382891974) · [Kaggle summary JSON](collection-gpu-summary.json)

| Records | Claims scored | Largest prompt | Draft verdict matches | Debate verdict matches | Self-revision verdict matches |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 12/12 | 3,656 tokens | 9/12 | 10/12 | 9/12 |
| 20 | 12/12 | 5,135 tokens | 9/12 | 11/12 | 9/12 |

The verdict-match counts include provisional labels. Twelve claims are enough to check whether both settings can run through all rounds on these inputs. A larger paired evaluation is needed to compare the methods' verdict accuracy.

On four claims with audited evidence, Qwen scanned the full collection in chunks and found a sufficient evidence set for all four. BM25 top 20 found three, missing `ms-02-068-2`. Each Qwen scan took 86–91 model calls and 325–374 seconds on one T4. The four-claim diagnostic included a known BM25 miss, so its hit rates describe this sample.

## Initial cluster configuration

The first GPU comparison supported BM25 top 20 with an 8,192-token context. Top 20 found sufficient evidence for nine more audited claims than top 10, and the 12 paired runs fit with room left for the 2,048-token retry. The token cap preserved all 20 records for each of the 480 iteration claims in the retrieval-only run.

## Larger shortlist comparison

The retrieval-only sweep ranked all 3,243 records for each of the 480 iteration claims. Under the same 3,700-token evidence cap, it found complete evidence for the following numbers of the 300 audited claims.

| Maximum records | Audited claims with sufficient evidence |
| --- | ---: |
| 20–25 | 296/300 |
| 26–27 | 298/300 |
| 28–30 | 299/300 |
| 31 | 300/300 |

The GPU comparison runs the 20-record baseline and each cutoff where retrieval coverage improved on the same 12 claims. It includes all four top-20 misses, four claims whose shortlists are trimmed below 31 by the evidence budget, and four claims from the earlier comparison. Each run records citation and verdict matches, actual prompt tokens, and any failures. [Comparison notebook](../kaggle/shortlist-comparison.ipynb) · [Kaggle run](https://www.kaggle.com/code/tomibogoeski/shortlist-comparison/log?scriptVersionId=382970190)

All 48 runs completed. A joint match requires both the reference verdict and an accepted evidence set. Scores below are out of 12 and describe a sample chosen to check the four known misses and long prompts.

| Maximum records | Sufficient shortlist | Draft joint | Debate joint | Self-revision joint | Largest prompt |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 8 | 8 | 8 | 8 | 4,916 |
| 26 | 10 | 10 | 10 | 10 | 5,380 |
| 28 | 11 | 11 | 11 | 11 | 5,159 |
| 31 | 12 | 11 | 11 | 11 | 5,232 |

The cluster development job uses up to **31** records. This cutoff retrieved every audited evidence set on development and achieved the same joint score as 28 in the GPU comparison. Final self-revision verdict matches were 12/12 at 31 and 11/12 at 28. The largest 31-record condition prompt left room for the 2,048-token retry in the 8,192-token context. [Cluster runbook](../data/evaluation-split/cluster-collection.md)

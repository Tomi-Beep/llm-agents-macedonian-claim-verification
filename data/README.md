# Benchmark datasets

All benchmark inputs use `sources`, `evidence` and `cases`. A published case’s `claim_source_id` points to where the statement appeared or was documented. The case’s `evidence_ids` point to the passages used to judge it. Each passage’s `source_id` points to its own source. The expected answer is in `verdict`.

| Dataset | Cases | Files |
| --- | ---: | --- |
| Original pilot | 30 | [`pilot-v1.json`](pilot-v1.json) |
| Published Macedonian claims | 18 | [Full set](public-claims/public-claims-v1.json) · [Batch 1](public-claims/batch-01.json) · [Batch 2](public-claims/batch-02.json) |
| MAKSTAT | 5,430 | [Full set](makstat/makstat-v1.json) · [Starter](makstat/starter.json) · [Batches](makstat/batches.zip) · [Method](makstat/README.md) |
| Eurostat | 4,260 | [Full set](eurostat/eurostat-v1.json) · [Starter](eurostat/starter.json) · [Batches](eurostat/batches.zip) |

The [benchmark splits](evaluation-split/README.md) assign the reviewed pilot and statistical claims to 1,500 development cases and 8,220 held-out cases. The published Macedonian set is outside these splits pending review.

## Published Macedonian claims

The set has 10 supported claims, 7 contradicted claims and 1 with insufficient evidence. Statements are short Macedonian paraphrases of news coverage, a Reddit discussion and Facebook posts documented by Vistinomer. Topics include census figures, transport, GDP, tourism, employment and currency. The exchange-rate case judges the official middle rate for the stated day. The employment case uses the October employee and net-wage release. The 70% census claim remains insufficient because the official table leaves the ethnic breakdown of people counted through administrative records unspecified. The evidence for the Skopje transit case is a public operator statement reproduced by Vistinomer.

This is a selected set of published statements. The labels reflect the cited evidence, and the case mix cannot establish how common true or false claims are on any platform. Preserve source links and attribution if you share the data.

## Eurostat

The cases are written in Macedonian from real figures in 19 Eurostat tables spanning 11 topics. There are 603 cases about North Macedonia. The remaining cases cover other countries in the region, plus the EU aggregate. The full set contains 1,420 passages and 1,420 cases per verdict. Eurostat may republish figures submitted by national statistical offices, so overlapping Eurostat and MAKSTAT data can share an underlying source. [Eurostat API guide](https://ec.europa.eu/eurostat/en/web/user-guides/data-browser/api-data-access/api-getting-started)

Each passage gives three visible observations for one statistical series. Supported and contradicted labels follow from those figures. Insufficient-evidence cases need an observation held back from the entire batch. `provenance.json` in the archive records the API query, cell coordinates, original values and the rule used to derive each verdict. Treat cases that share a passage or series as related when comparing results. Attribute figures to Eurostat, European Commission, and retain source attribution when sharing them. [Eurostat reuse terms](https://ec.europa.eu/eurostat/help/copyright-notice)

## Use with the existing benchmark

Run `python run-benchmark.py --dataset path/to/batch.json --output results/batch-results.json` from the project folder. The benchmark reads the entire input’s evidence catalogue for each case, so use the batch archives for the full MAKSTAT and Eurostat runs. Each archive has its dataset JSON at `data/pilot-v1.json` inside each batch folder. Choose a separate output filename for every batch.

## Runner input formats

The pilot runner reads one UTF-8 JSON file. Its `evidence` array contains passages with unique string `id`, `title` and `text` fields. Its `cases` array contains claims with unique string `id`, `claim` and `verdict` fields and an `evidence_ids` array of passage IDs. Use the released `pilot-v1.json` as an example. `source_id` and the `sources` array document provenance.

The collection runner reads a ZIP archive. It expects `evidence.json` at the root, `<phase>/batches.json` listing batch names, and `<phase>/<batch>.json` for each listed batch. Each batch is an array of objects with a `case` in the same format as the pilot and a `reference` object. The `reference` contains the `verdict` and `evidence_sets`, where each inner array is one accepted set of passage IDs and an empty outer array means insufficient evidence. A row can also provide `verification_shortlist`, an ordered array of passage IDs to pass to the model.

Both runners accept `--model TAG`, where `TAG` is an installed Ollama model. Supply the matching `--tokenizer` JSON file for model calls made by the collection runner and use a separate `--output` for a different model. The prompts and three verdict strings are Macedonian. The reported scores use the default Qwen3-4B-Instruct-2507 model.

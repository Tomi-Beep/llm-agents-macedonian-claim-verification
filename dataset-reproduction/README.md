# Reproduce the benchmark datasets

This folder rebuilds the current benchmark JSON files from frozen inputs. The rebuild works offline with the Python standard library. It was verified on Windows with Python 3.13.15 and zlib 1.3.1.

From the project folder, run `python dataset-reproduction/rebuild.py` to verify a rebuild in a temporary directory. To keep the rebuilt files, run `python dataset-reproduction/rebuild.py --output rebuilt-datasets` with a new destination folder. The rebuilt files retain their `data/` paths.

| Dataset | Frozen input | How it becomes benchmark JSON |
| --- | --- | --- |
| MAKSTAT | `inputs.zip` contains 24 saved PxWeb downloads, including table metadata, request bodies, and replies. The generator uses 23 tables. | [`makstat.py`](steps/makstat.py) groups usable cells by their statistical series, generates the evidence, cases and labels, and builds the batches. It uses random seed `4084`. [`makstat_wording.py`](steps/makstat_wording.py) rewrites the claim text into Macedonian using the same saved rules. The rebuild then removes the historical `track` field to match the final corpus. |
| Eurostat | `inputs.zip` contains 19 saved Statistics API downloads with their exact query URLs and JSON-stat responses. | [`eurostat.py`](steps/eurostat.py) reads the table coordinates and values, constructs the evidence and cases, assigns the labels, and builds the batches. It uses random seed `4100`. |
| Published claims | [`published.py`](steps/published.py) preserves the 18 editorially selected claims, source URLs, evidence paraphrases and assigned verdicts as inputs. | The script writes the full corpus and the two batches. It replays the saved editorial choices. The source pages remain linked for review. |
| Original pilot | `inputs.zip` contains the reviewed pilot JSON. | The rebuild restores that edited snapshot byte for byte. The snapshot captures the historical review decisions. |

`inputs.sha256` verifies the frozen input archive. `expected.json` contains the reference SHA-256 hashes for all ten output files and all 269 JSON files inside the two batch archives. The rebuild restores the original archive timestamps before checking the ZIP hashes. Every generated JSON file is checked as bytes, including field order, formatting and line endings.

For a source audit, open `provenance.json` inside either rebuilt `batches.zip`. Look up an evidence ID under `records` to find its visible observations, withheld observation, exact source cell coordinates and verdict rules. The corresponding `tables` entry identifies the API query, and `inputs.zip` contains the downloaded reply used by the converter.

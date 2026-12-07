# Macedonian claim verification

Does feedback from a skeptic improve evidence selection or verdict accuracy when verifying claims in Macedonian? This project compares three investigator–skeptic rounds against six investigator-only revisions using the same Ollama model and starting answer. [Research question, preliminary results and related work](results/research-update.md)

- [Model and prompts](claim_verification.py) define the shared first answer and the two revision paths.
- [Benchmark runner](run-benchmark.py) gives the model the title and full passage of every evidence record in the input batch. It scores the selected evidence ID and verdict independently at each stage.
- [Datasets](data/README.md) include the 30-case reviewed pilot, 18 published claims, and 9,690 claims generated from MAKSTAT and Eurostat tables. [Dataset reproduction](dataset-reproduction/README.md) describes how to rebuild the files from frozen sources.
- [Results](results/research-update.md) link to the model outputs and timings available for review.

## Run the benchmark

With Ollama running, use these commands from the repository root.

```sh
python -m pip install -r requirements.txt
ollama pull qwen3:4b-instruct-2507-q4_K_M
python run-benchmark.py --limit 2
```

Omit `--limit` for the full 30-case pilot. Use `--dataset path/to/batch.json --output results/batch-results.json` to run another input. `--case-id` can be repeated to rerun specific cases while retaining the whole batch catalogue. Use the provided batches for MAKSTAT and Eurostat so the evidence fits the model context.

Results are saved after each attempted case. Rows with a `failure` record a model response that could not be parsed or validated after a retry. The default output is `results/pilot-results.json`. Use a different output path for each run you want to keep.

To run on Colab, open a [Colab notebook](colab/) and upload [the input bundle](colab/colab-inputs.zip) when prompted. The [Kaggle pilot notebook](kaggle/claim-verification-kaggle.ipynb) also runs the current benchmark. The [two-T4 throughput notebook](kaggle/two-t4-throughput.ipynb) preserves the code that produced the historical 156-claim results.

#!/bin/bash
#SBATCH --job-name=mk-claims-pilot
#SBATCH --partition=openlab-queue
#SBATCH --gres=gpu:standard:1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=slurm-%j.log

set -e
cd "$HOME/mk-claims-pilot"

export PATH="$PWD/ollama/bin:$PATH"
export OLLAMA_MODELS="$PWD/models"
# Derive a port from the job ID to separate concurrent Ollama servers.
export OLLAMA_HOST="127.0.0.1:$((20000 + SLURM_JOB_ID % 20000))"

nvidia-smi
ollama serve > "ollama-$SLURM_JOB_ID.log" 2>&1 &
ollama_pid=$!
# Stop this job's server when the script exits.
trap 'kill "$ollama_pid"' EXIT
sleep 5

ollama pull qwen3:4b-instruct-2507-q4_K_M
time .venv/bin/python -u run-benchmark.py
ollama ps

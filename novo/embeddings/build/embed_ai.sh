#!/bin/bash
#SBATCH --job-name=embed_ai
#SBATCH --account=p32824
#SBATCH --partition=gengpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=/gpfs/projects/p32824/NOVO/embeddings/logs/embed_ai_%j.out

export HF_HOME=/gpfs/projects/p32824/NOVO/models
export PYTHONNOUSERSITE=1
export PYTHONUNBUFFERED=1
export HF_HUB_OFFLINE=1
export HF_HUB_DISABLE_TELEMETRY=1

EPY=/gpfs/projects/p32824/NOVO/embeddings/env/bin/python

echo "Job started: $(date)"
cd /gpfs/projects/p32824/NOVO/embeddings
$EPY build/embed_ai_proposals.py "$@"
echo "Job finished: $(date)"

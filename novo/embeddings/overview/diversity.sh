#!/bin/bash
#SBATCH --job-name=novo_div
#SBATCH --account=p32824
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=/gpfs/projects/p32824/NOVO/embeddings/logs/diversity_%j.out

export PYTHONNOUSERSITE=1
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=4
EPY=/gpfs/projects/p32824/NOVO/embeddings/env/bin/python

echo "Job started: $(date)"
cd /gpfs/projects/p32824/NOVO/embeddings/overview
$EPY novo_diversity.py "$@"
$EPY novo_diversity_figs.py
echo "Job finished: $(date)"

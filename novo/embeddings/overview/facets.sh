#!/bin/bash
#SBATCH --job-name=novo_facets
#SBATCH --account=p32824
#SBATCH --partition=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=/gpfs/projects/p32824/NOVO/embeddings/logs/facets_%j.out

export PYTHONNOUSERSITE=1
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8
export MPLCONFIGDIR=/tmp/mpl_$SLURM_JOB_ID
EPY=/gpfs/projects/p32824/NOVO/embeddings/env/bin/python

echo "Job started: $(date)"
cd /gpfs/projects/p32824/NOVO/embeddings/overview
$EPY run_facets.py "$@"
echo "Job finished: $(date)"

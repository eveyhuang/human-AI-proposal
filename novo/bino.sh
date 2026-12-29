#!/bin/bash
#SBATCH --job-name=binoculars
#SBATCH --account=p32824
#SBATCH --partition=gengpu
#SBATCH --gres=gpu:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00
#SBATCH --output=/gpfs/projects/p32824/NOVO/logs/bino_%j.out

# Settings
export HF_HOME=/gpfs/projects/p32824/NOVO/models   # where the Falcon models are saved
export PYTHONNOUSERSITE=1                          # ignore old packages in ~/.local
export PYTHONUNBUFFERED=1                          # write log lines immediately
export HF_HUB_OFFLINE=1
export HF_HUB_DISABLE_TELEMETRY=1
PY=/gpfs/projects/p32824/NOVO/env/bin/python

# Log which GPU we got
echo "Job started: $(date)"
nvidia-smi

# Run the script
cd /gpfs/projects/p32824/NOVO/Binoculars
$PY run_bino.py

echo "Job finished: $(date)"

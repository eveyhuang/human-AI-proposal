#!/bin/bash
#SBATCH --job-name=embeddings
#SBATCH --account=p32824
#SBATCH --partition=gengpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#SBATCH --output=/gpfs/projects/p32824/NOVO/embeddings/logs/embeddings_%j.out
## Optional email when the job ends or fails (uncomment and add your address):
##SBATCH --mail-type=END,FAIL
##SBATCH --mail-user=YOUR_EMAIL@northwestern.edu

# Settings
export HF_HOME=/gpfs/projects/p32824/NOVO/models   # models are saved in project space, not home
export PYTHONNOUSERSITE=1                          # ignore old packages in ~/.local
export PYTHONUNBUFFERED=1                          # log lines appear immediately
# After the first successful run (models downloaded), uncomment to stay offline:
# export HF_HUB_OFFLINE=1

EPY=/gpfs/projects/p32824/NOVO/embeddings/env/bin/python

echo "Job started: $(date)"
nvidia-smi
cd /gpfs/projects/p32824/NOVO/embeddings
$EPY build/build_literature_embeddings.py
echo "Job finished: $(date)"
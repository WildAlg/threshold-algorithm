#!/bin/bash
#SBATCH --job-name=so-frontier
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=192G
#SBATCH --time=12:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err
cd /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
/home/ql324/.conda/envs/ai-cli/bin/python3 frontier_sweep.py 16 stackoverflow results/matched_space/stackoverflow_frontier.csv 3

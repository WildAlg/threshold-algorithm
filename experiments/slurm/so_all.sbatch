#!/bin/bash
#SBATCH --job-name=so-allbase
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G
#SBATCH --time=6:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err
cd /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
T=114206974 /home/ql324/.conda/envs/ai-cli/bin/python3 large_graph_baselines.py /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/test_graphs/stackoverflow 262160 stackoverflow 16 3 2400

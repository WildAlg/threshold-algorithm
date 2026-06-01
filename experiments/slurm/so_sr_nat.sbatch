#!/bin/bash
#SBATCH --job-name=so-srnat
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=3:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err
cd /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
SR_NAT_ONLY=1 /home/ql324/.conda/envs/ai-cli/bin/python3 graph_experiments.py stackoverflow /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/test_graphs/stackoverflow 114206974 262160 65 0.121

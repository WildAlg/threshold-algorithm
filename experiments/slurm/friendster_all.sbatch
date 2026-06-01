#!/bin/bash
#SBATCH --job-name=friend-allbase
#SBATCH --partition=bigmem
#SBATCH --account=pi_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=24
#SBATCH --mem=1800G
#SBATCH --time=12:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err
cd /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
T=4173724142 /home/ql324/.conda/envs/ai-cli/bin/python3 large_graph_baselines.py /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/big_graphs/com-friendster.edges 8388629 com-friendster 4 1 3600

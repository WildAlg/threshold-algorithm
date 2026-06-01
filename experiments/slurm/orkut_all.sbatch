#!/bin/bash
#SBATCH --job-name=orkut-allbase
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=256G
#SBATCH --time=4:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err
cd /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
T=627584181 /home/ql324/.conda/envs/ai-cli/bin/python3 large_graph_baselines.py /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/big_graphs/com-orkut.edges 1048594 com-orkut 8 3 1800

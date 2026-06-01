#!/bin/bash
#SBATCH --job-name=se-orkut
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=48G
#SBATCH --time=2:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err
cd /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
/home/ql324/.conda/envs/ai-cli/bin/python3 reservoir_stop_early.py orkut /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/big_graphs/com-orkut.edges 117185083 1048594 627584181 5

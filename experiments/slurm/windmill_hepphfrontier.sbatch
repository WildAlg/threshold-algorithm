#!/bin/bash
#SBATCH --job-name=wm-hepphfront
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=4:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err

# Finish item 6 (windmill vs all baselines, fast) FIRST, then the missing
# hepph frontier (item 4) into a SEPARATE csv with 10 trials to bound the
# slow-baseline cost. superuser+wiki frontier already saved in frontier.csv.
set -uo pipefail
PB=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
PY=/home/ql324/.conda/envs/ai-cli/bin/python3
cd "$PB"
echo "=== node $(hostname) cores=$(nproc) $(date) ==="
W=$(nproc)
echo "########## (item 6) windmill vs all baselines ##########"
$PY windmill_baselines.py $W
echo "########## (item 4) hepph frontier -> frontier_hepph.csv, 10 trials ##########"
$PY frontier_sweep.py $W cit-HepPh "$PB/results/matched_space/frontier_hepph.csv" 10
echo "=== DONE $(date) ==="
wc -l results/matched_space/windmill_baselines.csv results/matched_space/frontier_hepph.csv
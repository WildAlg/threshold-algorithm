#!/bin/bash
#SBATCH --job-name=matched-compare
#SBATCH --partition=scavenge
#SBATCH --account=pi_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=3:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err

# Matched-space comparison + extended real-graph poor-T ablation.
# All baselines run at M=S (adaptive's self-selected storage), exact T.
set -uo pipefail
PB=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
PY=/home/ql324/.conda/envs/ai-cli/bin/python3
cd "$PB"
echo "=== node $(hostname); cores=$(nproc); date $(date) ==="
$PY -c "import numpy,sys;print('numpy',numpy.__version__,'py',sys.version.split()[0])"
W=$(nproc)

echo "########## (1) matched-space: all baselines at M=S, exact T ##########"
$PY matched_space.py --graphs sx-superuser,wiki-talk,cit-HepPh --workers $W \
    --out results/matched_space/matched_space.csv

echo "########## (2) extended poor-T ablation on real graphs at M=S ##########"
$PY real_t_ablation.py $W sx-superuser,wiki-talk,cit-HepPh

echo "=== ALL DONE: $(date) ==="
echo "--- matched_space.csv ---"; column -t -s, results/matched_space/matched_space.csv
echo "--- real_t_ablation.csv ---"; column -t -s, results/poor_t/real_t_ablation.csv

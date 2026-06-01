#!/bin/bash
#SBATCH --job-name=frontier-windmill
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=6:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err

# Item 4 (accuracy-vs-space frontier, all baselines, 3 real graphs) +
# item 6 (windmill family vs all baselines). Both reuse matched_space.py.
set -uo pipefail
PB=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
PY=/home/ql324/.conda/envs/ai-cli/bin/python3
cd "$PB"
echo "=== node $(hostname) cores=$(nproc) $(date) ==="
W=$(nproc)
echo "########## (item 4) frontier space sweep ##########"
$PY frontier_sweep.py $W sx-superuser,wiki-talk,cit-HepPh
echo "########## (item 6) windmill vs all baselines ##########"
$PY windmill_baselines.py $W
echo "=== DONE $(date) ==="
wc -l results/matched_space/frontier.csv results/matched_space/windmill_baselines.csv
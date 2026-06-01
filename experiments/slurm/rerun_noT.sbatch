#!/bin/bash
#SBATCH --job-name=rerun-noT
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=5:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err

# SPACE-ONLY re-run: run_baseline now passes NO true T (ctx['T']=0), so every
# algorithm gets only the budget M. Re-generates the matched-space comparison,
# the Q-sweep, the frontier, and the windmill comparison with no T leaked.
set -uo pipefail
PB=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
PY=/home/ql324/.conda/envs/ai-cli/bin/python3
cd "$PB"; W=$(nproc)
echo "=== node $(hostname) cores=$W $(date) ==="
echo "##### matched-space (M=S, no T) #####"
$PY matched_space.py --graphs sx-superuser,wiki-talk,cit-HepPh --workers $W --out results/matched_space/matched_space.csv
echo "##### matched Q-sweep (no T) #####"
$PY matched_qsweep.py $W
echo "##### frontier su+wiki (no T) #####"
$PY frontier_sweep.py $W sx-superuser,wiki-talk results/matched_space/frontier.csv 20
echo "##### frontier hepph (no T, 10 trials) #####"
$PY frontier_sweep.py $W cit-HepPh results/matched_space/frontier_hepph.csv 10
echo "##### windmill (no T) #####"
$PY windmill_baselines.py $W
echo "=== DONE $(date) ==="
wc -l results/matched_space/matched_space.csv results/matched_space/matched_Qsweep.csv results/matched_space/frontier.csv results/matched_space/frontier_hepph.csv results/matched_space/windmill_baselines.csv

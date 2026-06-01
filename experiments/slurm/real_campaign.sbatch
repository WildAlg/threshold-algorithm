#!/bin/bash
#SBATCH --job-name=e1-full-threshold
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=6:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# E1-thr-real (+ first-order E2/E3): rebuilt GBBS threshold binary on
# the 3 real temporal streams at f=0.05/0.10/0.15/0.20, 20 random
# orderings, regenerating table:ro with measured numbers + realized
# stored space S + peak RSS.

set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
E7=$RO/e7_heavy_edge
mkdir -p "$E7/logs" "$E7/results"

echo "=== node: $(hostname) ; cpus: $(nproc) ; date: $(date) ==="
cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/StreamingTriangles"; rm -f StreamingTriangle
make CC=g++ 2>&1 | tail -3
[[ -x StreamingTriangle ]] || { echo "FATAL build" >&2; exit 1; }
echo "=== binary rebuilt ==="

cd "$E7"
# FULL graphs (run_real.py GRAPHS now points to test_graphs/hepph,
# test_graphs/superuser, wiki_test/wiki.ab). table:ro cols are
# f=0.05/0.10/0.15/0.20; add 0.02 for the frontier.
/usr/bin/python3 run_real.py --fracs 0.02,0.05,0.10,0.15,0.20 --mult 5 \
    --trials 20 --workers 12 --out results/e1_full.csv

echo "=== E1-full complete: $(date) ==="
cat results/e1_full.csv
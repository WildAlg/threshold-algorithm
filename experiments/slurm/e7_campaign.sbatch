#!/bin/bash
#SBATCH --job-name=e7-heavy-edge
#SBATCH --partition=scavenge
#SBATCH --account=pi_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=2:30:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# E7 heavy-edge (rho = eta^3/T^2) campaign on the synthetic windmill+
# disjoint-triangle streams. Rebuilds the GBBS threshold binary on the
# compute node (so -march=native matches the run host), then runs:
#   (1) main accuracy-vs-rho sweep: all 155 graphs x {mult=5} x
#       {frac=0.01,0.05,0.10} x trials=10
#   (2) Q-correction sweep: heavy families (rho>=0.05) x
#       {mult=2,5,10,20,40} x {frac=0.05} x trials=10

set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
E7=$RO/e7_heavy_edge
mkdir -p "$E7/logs" "$E7/results"
cd "$RO"

echo "=== node: $(hostname) ; cpus: $(nproc) ; date: $(date) ==="

# --- Rebuild the binary on this node (guarantees ISA compatibility) ---
cd "$RO/gbbs"
git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/StreamingTriangles"
rm -f StreamingTriangle
make CC=g++ 2>&1 | tail -3
if [[ ! -x StreamingTriangle ]]; then
  echo "FATAL: build failed" >&2; exit 1
fi
# Smoke test: must run on this node.
SMOKE=$("$RO/gbbs/benchmarks/StreamingTriangles/StreamingTriangle" \
  -i /nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/dropbox_graphs/extracted/threshold_src/synthetic_triangle_streams/graphs/graph_b10_h10_alpha1p0_seed0.edges \
  -mult 5 -s -rand -rand_trial -minimum_sample 30 -trials 2 -rounds 1 \
  "$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h" 2>&1 | grep -c "Mean")
if [[ "$SMOKE" -lt 1 ]]; then echo "FATAL: smoke test failed" >&2; exit 1; fi
echo "=== binary rebuilt + smoke OK ==="

cd "$E7"
PY=/usr/bin/python3
W=8

echo "=== (1) MAIN accuracy-vs-rho sweep ==="
$PY run_e7.py --mults 5 --fracs 0.01,0.05,0.10 --trials 10 \
    --workers $W --out results/e7_main.csv

echo "=== (2) Q-correction (mult) sweep on heavy families ==="
$PY run_e7.py --heavy-families --min-rho 0.05 \
    --mults 2,5,10,20,40 --fracs 0.05 --trials 10 \
    --workers $W --out results/e7_multsweep.csv

echo "=== E7 CAMPAIGN COMPLETE: $(date) ==="
wc -l results/e7_main.csv results/e7_multsweep.csv
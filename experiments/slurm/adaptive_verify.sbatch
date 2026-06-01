#!/bin/bash
#SBATCH --job-name=adaptive-verify
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=2:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# Authoritative adaptive (S, error) at the matched Q, many INDEPENDENT
# trials (-seed -> srand(base+trial)) and two base seeds, to settle the
# table:adaptive value (the old .026 vs the 20-trial qsweep .056 for
# superuser@Q=140). GBBS whole-graph exact count is parlay-parallel.
set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
E7=$RO/e7_heavy_edge
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
mkdir -p "$E7/logs" "$E7/results"
echo "=== node $(hostname) cores=$(nproc) $(date) ==="
cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/StreamingTriangles"; rm -f StreamingTriangle
make CC=g++ 2>&1 | tail -2
BIN=$RO/gbbs/benchmarks/StreamingTriangles/StreamingTriangle
[[ -x "$BIN" ]] || { echo FATAL >&2; exit 1; }
export PARLAY_NUM_THREADS=$(nproc)

OUT=$E7/results/adaptive_verify.csv
echo "graph,mult,seed,trials,S,mean_err,std_err" > "$OUT"
# (graph, file, mult, trials) -- mult chosen so S = the matched budget
run() {  # $1 label $2 file $3 mult $4 trials $5 seed
  R=$($BIN -i "$2" -mult $3 -s -rand -rand_trial -seed $5 -minimum_sample 1 \
        -trials $4 -rounds 1 $EMPTY 2>&1)
  S=$(echo "$R"|grep "### S:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
  ME=$(echo "$R"|grep "### Mean:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
  SD=$(echo "$R"|grep "### Standard Div:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
  echo "$1,$3,$5,$4,${S:-NA},${ME:-NA},${SD:-NA}" >> "$OUT"
  echo "  $1 mult=$3 seed=$5 trials=$4 S=${S:-NA} err=${ME:-NA}"
}
for seed in 31 77 123; do
  run superuser $RO/test_graphs/superuser          10 50 $seed
  run wiki      $RO/test_graphs/wiki_test/wiki.ab   20 50 $seed
  run hepph     $RO/test_graphs/hepph               10 20 $seed
done
echo "=== DONE $(date) ==="
column -t -s, "$OUT"

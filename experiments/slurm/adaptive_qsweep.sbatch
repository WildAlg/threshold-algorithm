#!/bin/bash
#SBATCH --job-name=adaptive-qsweep
#SBATCH --partition=scavenge
#SBATCH --account=pi_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=4:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# Adaptive Q-ablation on the REAL graphs: vary Q (=mult*ceil(log m)),
# record S (stored edges) and mean rel error of the threshold/adaptive
# algorithm (no budget; minimum_sample=1). Q is swept via -mult.
# GBBS whole-graph exact count is parlay-parallel -> use all cores.
set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
E7=$RO/e7_heavy_edge
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
mkdir -p "$E7/logs" "$E7/results"
echo "=== node $(hostname); cores=$(nproc); date $(date) ==="

# rebuild threshold binary in-job (ISA safety: makefile uses -march=native)
cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/StreamingTriangles"; rm -f StreamingTriangle
make CC=g++ 2>&1 | tail -2
BIN=$RO/gbbs/benchmarks/StreamingTriangles/StreamingTriangle
[[ -x "$BIN" ]] || { echo "FATAL build" >&2; exit 1; }
export PARLAY_NUM_THREADS=$(nproc)

OUT=$E7/results/adaptive_real.csv
echo "graph,m,mult,Q,S,S_frac,mean_err,std_err,trials" > "$OUT"
declare -A GF GT GTR
GF[superuser]=$RO/test_graphs/superuser;          GT[superuser]=1543161;   GTR[superuser]=20
GF[wiki]=$RO/test_graphs/wiki_test/wiki.ab;       GT[wiki]=1014954;        GTR[wiki]=20
GF[hepph]=$RO/test_graphs/hepph;                  GT[hepph]=195758685;     GTR[hepph]=8
MULTS="2 5 10 20 50 100 200"
for g in superuser wiki hepph; do
  f=${GF[$g]}; T=${GT[$g]}; TR=${GTR[$g]}
  # m for S_frac
  m=$(wc -l < "$f")
  for mult in $MULTS; do
    R=$($BIN -i "$f" -mult $mult -s -rand -rand_trial -seed 31 -minimum_sample 1 \
            -trials $TR -rounds 1 $EMPTY 2>&1)
    S=$(echo "$R" | grep "### S:" | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
    ME=$(echo "$R" | grep "### Mean:" | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
    SD=$(echo "$R" | grep "### Standard Div:" | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
    Q=$(python3 -c "import math;print(int($mult*math.ceil(math.log($m))))" 2>/dev/null)
    SF=$(python3 -c "print(round(${S:-0}/$m,5))" 2>/dev/null)
    echo "$g,$m,$mult,${Q:-NA},${S:-NA},${SF:-NA},${ME:-NA},${SD:-NA},$TR" >> "$OUT"
    echo "  $g mult=$mult Q=${Q:-NA} S=${S:-NA} (${SF:-NA}) err=${ME:-NA}"
  done
done
echo "=== DONE $(date) ==="
column -t -s, "$OUT"

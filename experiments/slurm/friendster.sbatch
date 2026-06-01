#!/bin/bash
#SBATCH --job-name=friendster-adaptive
#SBATCH --partition=bigmem
#SBATCH --account=pi_ql324
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=48
#SBATCH --mem=1000G
#SBATCH --time=8:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# Experiment G: the adaptive (threshold) algorithm on com-Friendster
# (1.806e9 edges). Early stopping => it reads only a short prefix and halts,
# so it runs where a whole-stream reservoir sampler would have to ingest all
# 1.8B edges. Known T = 4,173,724,142 (used to sanity-check the estimate).
set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
BG=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/big_graphs
E7=$RO/e7_heavy_edge
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
mkdir -p "$E7/logs" "$E7/results"
echo "=== node $(hostname) cores=$(nproc) mem=$(free -g|awk '/Mem/{print $2}')G $(date) ==="

# strip SNAP '#' comment header -> whitespace edge list the GBBS reader accepts
if [[ ! -s "$BG/com-friendster.edges" ]]; then
  echo "stripping comments..."; grep -v '^#' "$BG/com-friendster.txt" > "$BG/com-friendster.edges"
fi
echo "friendster edges: $(wc -l < $BG/com-friendster.edges)"

cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/StreamingTriangles"; rm -f StreamingTriangle; make CC=g++ 2>&1 | tail -1
BIN=$RO/gbbs/benchmarks/StreamingTriangles/StreamingTriangle
[[ -x "$BIN" ]] || { echo FATAL build >&2; exit 1; }
export PARLAY_NUM_THREADS=$(nproc)

echo "########## adaptive on Friendster (mult=10, GT, 2 trials, timed) ##########"
/usr/bin/time -v $BIN -i "$BG/com-friendster.edges" -mult 10 -s -rand -rand_trial -seed 31 \
   -minimum_sample 1 -trials 2 -rounds 1 $EMPTY > /tmp/fr_thr.out 2>/tmp/fr_thr.time || true
grep -E "### " /tmp/fr_thr.out | tail -10
S=$(grep "### S:" /tmp/fr_thr.out | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
ME=$(grep "### Mean:" /tmp/fr_thr.out | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
RSS=$(grep "Maximum resident" /tmp/fr_thr.time | grep -oE "[0-9]+")
WALL=$(grep "Elapsed (wall" /tmp/fr_thr.time | sed 's/.*: //')
OUT=$E7/results/friendster.csv
echo "graph,m,T_known,S,S_frac,mean_err,maxRSS_KB,wall" > "$OUT"
m=$(wc -l < "$BG/com-friendster.edges")
SF=$(python3 -c "print(round(${S:-0}/$m,6))" 2>/dev/null)
echo "com-friendster,$m,4173724142,${S:-NA},${SF:-NA},${ME:-NA},${RSS:-NA},${WALL:-NA}" >> "$OUT"
echo "=== DONE $(date) ==="; column -t -s, "$OUT"

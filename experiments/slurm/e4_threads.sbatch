#!/bin/bash
#SBATCH --job-name=e4-threads
#SBATCH --partition=day_amd
#SBATCH --account=pi_ql324
#SBATCH --exclusive
#SBATCH --nodes=1
#SBATCH --time=8:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# E4 (cheap) parallel-scaling thread sweep. The GBBS triangle counter the
# threshold algorithm calls is parlay-parallel; we sweep PARLAY_NUM_THREADS
# and measure the streaming-phase time (### Mean Stream ms, which excludes
# the offline ground-truth count). -seed 42 makes every thread count run
# the SAME orderings, so the speedup is apples-to-apples.

set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
E7=$RO/e7_heavy_edge
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
mkdir -p "$E7/logs" "$E7/results"
echo "=== node $(hostname); cores=$(nproc); date $(date) ==="

cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/StreamingTriangles"; rm -f StreamingTriangle
make CC=g++ 2>&1 | tail -2
[[ -x StreamingTriangle ]] || { echo "FATAL build"; exit 1; }
BIN=$RO/gbbs/benchmarks/StreamingTriangles/StreamingTriangle

NCORES=$(nproc)
THREADS="1 2 4 8 16 32"
[[ $NCORES -ge 64 ]] && THREADS="$THREADS 64"
[[ $NCORES -ge 128 ]] && THREADS="$THREADS 128"

declare -A GF GM
GF[hepph]=$RO/test_graphs/hepph;  GM[hepph]=3148447
GF[wiki]=$RO/wiki;                GM[wiki]=2787967
ORKUT=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/big_graphs/com-orkut.edges
GRAPHS="hepph wiki"
if [[ -s "$ORKUT" ]]; then GF[orkut]=$ORKUT; GM[orkut]=$(wc -l < "$ORKUT"); GRAPHS="$GRAPHS orkut"; fi

OUT=$E7/results/e4_threads.csv
echo "graph,threads,frac,stream_ms,wall_s" > "$OUT"
for g in $GRAPHS; do
  S=$(python3 -c "print(int(0.10*${GM[$g]}))")
  for t in $THREADS; do
    R=$(PARLAY_NUM_THREADS=$t /usr/bin/time -f "WALL=%e" $BIN -i ${GF[$g]} \
        -mult 5 -s -rand -rand_trial -seed 42 -no_ground_truth \
        -minimum_sample $S -trials 3 -rounds 1 $EMPTY 2>&1)
    SM=$(echo "$R" | grep "### Mean Stream ms:" | tail -1 | grep -oE "[0-9.]+" | tail -1)
    WALL=$(echo "$R" | grep -oE "WALL=[0-9.]+" | tail -1 | cut -d= -f2)
    echo "$g,$t,0.10,${SM:-NA},${WALL:-NA}" | tee -a "$OUT"
  done
done

echo "=== E4 SPEEDUP (stream-phase) ==="
python3 - "$OUT" <<'PY'
import csv,sys
from collections import defaultdict
rows=list(csv.DictReader(open(sys.argv[1])))
by=defaultdict(dict)
for r in rows:
    try: by[r["graph"]][int(r["threads"])]=float(r["stream_ms"])
    except: pass
for g,d in by.items():
    base=d.get(1)
    print(f"\n{g}: stream_ms / speedup vs 1 thread")
    for t in sorted(d):
        sp=base/d[t] if base and d[t] else float('nan')
        print(f"  t={t:>3}: {d[t]:>9.1f} ms   speedup {sp:.2f}x")
PY
echo "=== DONE $(date) ==="
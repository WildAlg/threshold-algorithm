#!/bin/bash
#SBATCH --job-name=com-orkut
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=8:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space/%x-%j.err

# Item 3: large graph com-orkut (~117M edges). The GBBS binaries
# (adaptive threshold + MV20) carry the scalability result; a subset of
# O(m) Python baselines runs at the matched space with few fork-shared
# workers.
set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
PB=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
G=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/big_graphs/com-orkut.edges
PY=/home/ql324/.conda/envs/ai-cli/bin/python3
mkdir -p "$PB/results/matched_space"
echo "=== node $(hostname) cores=$(nproc) mem $(free -g|awk '/Mem/{print $2}')G $(date) ==="

# rebuild both binaries in-job
cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
( cd "$RO/gbbs/benchmarks/StreamingTriangles"; rm -f StreamingTriangle; make CC=g++ 2>&1 | tail -1 )
( cd "$RO/gbbs/benchmarks/McGregorVorotnikova20"; rm -f StreamingTriangle; make CC=g++ 2>&1 | tail -1 )
THR=$RO/gbbs/benchmarks/StreamingTriangles/StreamingTriangle
MV=$RO/gbbs/benchmarks/McGregorVorotnikova20/StreamingTriangle
export PARLAY_NUM_THREADS=$(nproc)

echo "########## smoke: can the binary read com-orkut? (no GT, 1 trial) ##########"
$THR -i "$G" -mult 10 -s -rand -rand_trial -seed 31 -no_ground_truth -minimum_sample 1 -trials 1 -rounds 1 $EMPTY 2>&1 | grep -E "### m:|### S:" | head

echo "########## adaptive (GBBS) with GT, mult=10, 3 trials, time+mem ##########"
/usr/bin/time -v $THR -i "$G" -mult 10 -s -rand -rand_trial -seed 31 -minimum_sample 1 -trials 3 -rounds 1 $EMPTY > /tmp/orkut_thr.out 2>/tmp/orkut_thr.time || true
S=$(grep "### S:" /tmp/orkut_thr.out | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
T=$(grep -iE "### Triangles:|### T:|exact" /tmp/orkut_thr.out | grep -oE "[0-9]+" | tail -1)
ME=$(grep "### Mean:" /tmp/orkut_thr.out | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
MAXRSS=$(grep "Maximum resident" /tmp/orkut_thr.time | grep -oE "[0-9]+")
WALL=$(grep "Elapsed (wall" /tmp/orkut_thr.time | sed 's/.*: //')
grep -E "### " /tmp/orkut_thr.out | tail -8
echo "ADAPTIVE: S=$S  T=$T  err=$ME  maxRSS_KB=$MAXRSS  wall=$WALL"

echo "########## MV20 (GBBS) with GT, eps=0.1, 3 trials ##########"
$MV -i "$G" -eps 0.1 -trials 3 -s $EMPTY > /tmp/orkut_mv.out 2>&1 || true
MVE=$(grep "### Mean:" /tmp/orkut_mv.out | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
MVS=$(grep "### S:" /tmp/orkut_mv.out | awk '{s+=$3;n++} END{if(n)printf "%.0f",s/n}')
grep -E "### " /tmp/orkut_mv.out | tail -6
echo "MV20: err=$MVE  S=$MVS"

# record GBBS results
OUT=$PB/results/matched_space/com_orkut_gbbs.csv
echo "method,S,T,mean_err,maxRSS_KB,wall" > "$OUT"
echo "Adaptive(GBBS),$S,$T,$ME,$MAXRSS,$WALL" >> "$OUT"
echo "MV20(GBBS),$MVS,$T,$MVE,," >> "$OUT"
echo "--- com_orkut_gbbs.csv ---"; column -t -s, "$OUT"

echo "########## Python subset at M=S (4 workers, 3 trials) ##########"
if [[ -n "${S:-}" && -n "${T:-}" ]]; then
  cd "$PB"; T=$T $PY com_orkut_baselines.py "$S" 4 3 || echo "python subset failed (noted)"
else
  echo "no S/T parsed; skipping python subset"
fi
echo "=== DONE $(date) ==="

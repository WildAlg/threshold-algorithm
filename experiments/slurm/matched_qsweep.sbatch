#!/bin/bash
#SBATCH --job-name=matched-qsweep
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

# Matched-space comparison swept over Q in {1,5,10,50,100}:
#  (1) threshold binary self-selects S at each Q (cutoff=Q-1), with GT;
#  (2) every baseline runs at M=S with exact T.
set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
PB=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket
E7=$RO/e7_heavy_edge
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
PY=/home/ql324/.conda/envs/ai-cli/bin/python3
mkdir -p "$E7/results" "$PB/results/matched_space"
echo "=== node $(hostname) cores=$(nproc) $(date) ==="

# (0) rebuild threshold binary in-job (has the new -cutoff flag)
cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/StreamingTriangles"; rm -f StreamingTriangle
make CC=g++ 2>&1 | tail -2
BIN=$RO/gbbs/benchmarks/StreamingTriangles/StreamingTriangle
[[ -x "$BIN" ]] || { echo FATAL build >&2; exit 1; }
export PARLAY_NUM_THREADS=$(nproc)

# (1) adaptive S + error per (graph, Q); cutoff=Q-1
OUT=$E7/results/adaptive_Qmatched.csv
echo "graph,Q,cutoff,S,S_frac,mean_err,std_err,trials" > "$OUT"
declare -A GF GT GTR
GF[superuser]=$RO/test_graphs/superuser;        GT[superuser]=1543161;   GTR[superuser]=20
GF[wiki]=$RO/test_graphs/wiki_test/wiki.ab;     GT[wiki]=1014954;        GTR[wiki]=20
GF[hepph]=$RO/test_graphs/hepph;                GT[hepph]=195758685;     GTR[hepph]=8
for g in superuser wiki hepph; do
  f=${GF[$g]}; T=${GT[$g]}; TR=${GTR[$g]}; m=$(wc -l < "$f")
  for Q in 1 5 10 50 100; do
    c=$((Q-1))
    R=$($BIN -i "$f" -cutoff $c -s -rand -rand_trial -seed 31 -minimum_sample 1 \
          -trials $TR -rounds 1 $EMPTY 2>&1)
    S=$(echo "$R"|grep "### S:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
    ME=$(echo "$R"|grep "### Mean:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
    SD=$(echo "$R"|grep "### Standard Div:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
    SF=$($PY -c "print(round(${S:-0}/$m,5))" 2>/dev/null)
    echo "$g,$Q,$c,${S:-NA},${SF:-NA},${ME:-NA},${SD:-NA},$TR" >> "$OUT"
    echo "  $g Q=$Q (cutoff=$c) S=${S:-NA} err=${ME:-NA}"
  done
done
echo "--- adaptive_Qmatched.csv ---"; column -t -s, "$OUT"

# (2) all baselines at M=S for each (graph,Q)
echo "########## matched baselines at each M=S ##########"
cd "$PB"
$PY matched_qsweep.py $(nproc)
echo "=== DONE $(date) ==="
column -t -s, "$PB/results/matched_space/matched_Qsweep.csv" | head -40

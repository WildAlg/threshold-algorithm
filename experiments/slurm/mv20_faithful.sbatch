#!/bin/bash
#SBATCH --job-name=mv20-faithful
#SBATCH --partition=priority
#SBATCH --account=prio_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=3:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# Faithful MV20 (GBBS binary) accuracy-vs-space frontier: sweep eps and
# record the REALIZED stored space S and the error, per real graph. These
# replace the non-faithful Python budget-MV20 in the frontier/matched
# comparisons.
set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
E7=$RO/e7_heavy_edge
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
mkdir -p "$E7/logs" "$E7/results"
echo "=== node $(hostname) cores=$(nproc) $(date) ==="
cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/McGregorVorotnikova20"; rm -f StreamingTriangle; make CC=g++ 2>&1 | tail -1
MV=$RO/gbbs/benchmarks/McGregorVorotnikova20/StreamingTriangle
[[ -x "$MV" ]] || { echo FATAL >&2; exit 1; }
export PARLAY_NUM_THREADS=$(nproc)

OUT=$E7/results/mv20_faithful.csv
echo "graph,eps,S,S_frac,mean_err,std_err,trials" > "$OUT"
declare -A GF GTR
GF[superuser]=$RO/test_graphs/superuser;        GTR[superuser]=10
GF[wiki]=$RO/test_graphs/wiki_test/wiki.ab;     GTR[wiki]=10
GF[hepph]=$RO/test_graphs/hepph;                GTR[hepph]=5
for g in superuser wiki hepph; do
  f=${GF[$g]}; TR=${GTR[$g]}; m=$(wc -l < "$f")
  for eps in 0.05 0.1 0.15 0.2 0.3 0.5; do
    R=$($MV -i "$f" -eps $eps -trials $TR -s $EMPTY 2>&1)
    S=$(echo "$R"|grep "### S:"|awk '{s+=$3;n++} END{if(n)printf "%.0f",s/n}')
    ME=$(echo "$R"|grep "### Mean:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
    SD=$(echo "$R"|grep "### Standard Div:"|tail -1|grep -oE "[0-9.eE+-]+"|tail -1)
    SF=$(python3 -c "print(round(${S:-0}/$m,5))" 2>/dev/null)
    echo "$g,$eps,${S:-NA},${SF:-NA},${ME:-NA},${SD:-NA},$TR" >> "$OUT"
    echo "  $g eps=$eps S=${S:-NA} (${SF:-NA}) err=${ME:-NA}"
  done
done
echo "=== DONE $(date) ==="; column -t -s, "$OUT"

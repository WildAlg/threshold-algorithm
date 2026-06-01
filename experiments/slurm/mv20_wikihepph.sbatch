#!/bin/bash
#SBATCH --job-name=mv20-poort-wh
#SBATCH --partition=scavenge
#SBATCH --account=pi_ql324
#SBATCH --requeue
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=2:00:00
#SBATCH --output=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.out
#SBATCH --error=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/logs/%x-%j.err

# Finish Exp2: MV20 -t_estimate sweep on wiki + hepph (superuser already
# in mv20_poort.csv). MV20's whole-graph Triangle count is parlay-parallel,
# so we use the allocated cores. Appends rows; true T used only for error.
set -uo pipefail
RO=/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder
E7=$RO/e7_heavy_edge
EMPTY=$RO/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
mkdir -p "$E7/logs"
echo "=== node $(hostname); cores=$(nproc); date $(date) ==="

# rebuild MV20 in-job (ISA safety on the compute node)
cd "$RO/gbbs"; git init . >/dev/null 2>&1 || true
cd "$RO/gbbs/benchmarks/McGregorVorotnikova20"; rm -f StreamingTriangle
make CC=g++ 2>&1 | tail -2
MV=$RO/gbbs/benchmarks/McGregorVorotnikova20/StreamingTriangle
[[ -x "$MV" ]] || { echo "FATAL build" >&2; exit 1; }

OUT=$E7/results/mv20_poort.csv
[[ -s "$OUT" ]] || echo "graph,true_T,factor,t_estimate,eps,mean_err,std_err,mean_S" > "$OUT"
declare -A GF GT
GF[wiki]=$RO/wiki;                 GT[wiki]=8113676
GF[hepph]=$RO/test_graphs/hepph;   GT[hepph]=195758685
EPS=0.1; FACTORS="0.01 0.1 0.5 1 2 10 100"
export PARLAY_NUM_THREADS=$(nproc)
for g in wiki hepph; do
  T=${GT[$g]}
  # skip if this graph already has rows (idempotent)
  if grep -q "^$g," "$OUT"; then echo "$g already present, skipping"; continue; fi
  for fac in $FACTORS; do
    TE=$(python3 -c "print(max(1,int($fac*$T)))")
    R=$($MV -i ${GF[$g]} -eps $EPS -trials 5 -t_estimate $TE -s $EMPTY 2>&1)
    ME=$(echo "$R" | grep "### Mean:" | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
    SD=$(echo "$R" | grep "### Standard Div:" | tail -1 | grep -oE "[0-9.eE+-]+" | tail -1)
    MS=$(echo "$R" | grep "### S:" | awk '{s+=$3;n++} END{if(n)printf "%.0f",s/n}')
    echo "$g,$T,$fac,$TE,$EPS,${ME:-NA},${SD:-NA},${MS:-NA}" >> "$OUT"
    echo "  $g factor=$fac err=${ME:-NA} S=${MS:-NA}"
  done
done
echo "=== MV20 wiki+hepph done: $(date) ==="
column -t -s, "$OUT"
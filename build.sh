#!/usr/bin/env bash
# Build the GBBS C++ binaries used in the paper:
#   - threshold (adaptive) streaming triangle counter   -> algorithm/gbbs/benchmarks/StreamingTriangles/StreamingTriangle
#   - MV20 baseline                                      -> algorithm/gbbs/benchmarks/McGregorVorotnikova20/StreamingTriangle
#   - exact parallel counter (Shun-Tangwongsan, ground truth) -> .../TriangleCounting/ShunTangwongsan15/Triangle
#
# The GBBS makefiles normally derive their root via `git rev-parse`; here we
# pass an absolute ROOTDIR instead, so no git checkout is required.
#
# Usage:  ./build.sh            (uses g++)
#         CC=clang++ ./build.sh (override compiler; needs C++17, e.g. g++>=7)
set -euo pipefail
GBBS="$(cd "$(dirname "$0")/algorithm/gbbs" && pwd)"
CC="${CC:-g++}"

for b in StreamingTriangles McGregorVorotnikova20 TriangleCounting/ShunTangwongsan15; do
  echo ">>> building benchmarks/$b"
  ( cd "$GBBS/benchmarks/$b" && make ROOTDIR="$GBBS/" CC="$CC" )
done

echo ""
echo "Built binaries:"
ls -1 "$GBBS"/benchmarks/StreamingTriangles/StreamingTriangle \
      "$GBBS"/benchmarks/McGregorVorotnikova20/StreamingTriangle \
      "$GBBS"/benchmarks/TriangleCounting/ShunTangwongsan15/Triangle 2>/dev/null

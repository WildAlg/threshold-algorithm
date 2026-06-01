#!/usr/bin/env python3
"""
preprocess.py -- turn a raw SNAP / Network Repository edge list into the
deduplicated, undirected, simple-graph integer edge *stream* used throughout
this paper (one ``u v`` per line, in arrival order).

This is the exact preprocessing applied to every dataset in the paper:

  1. skip comment / header lines (those starting with '#' or '%');
  2. read the first two integers on each remaining line (whitespace- or
     comma-separated) as an edge (u, v) -- any further columns, e.g. SNAP
     timestamps, are ignored;
  3. drop self-loops (u == v);
  4. canonicalize each edge as the unordered pair (min(u,v), max(u,v)) and
     keep only its FIRST occurrence, so the output is a simple undirected
     graph whose edge order is the source's arrival/temporal order;
  5. optionally (--relabel) remap vertex ids to a contiguous range
     0..n-1 in order of first appearance.

The streaming algorithms in this repo consume exactly this format: the GBBS
binary via ``-i <file>`` and the Python baselines via their edge loader.

Usage:
    python3 preprocess.py RAW_INPUT OUT [--relabel]

Example (reproduce sx-stackoverflow from SNAP):
    wget https://snap.stanford.edu/data/sx-stackoverflow.txt.gz
    gunzip sx-stackoverflow.txt.gz
    python3 preprocess.py sx-stackoverflow.txt stackoverflow --relabel

The resulting edge count m and (with an exact counter) triangle count T match
the statistics reported in Table 1 of the paper. Vertex ids may differ from
our shipped files when --relabel is used, but the graph is isomorphic.
"""
import argparse
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", help="raw edge-list file (SNAP / Network Repository)")
    ap.add_argument("out", help="output edge-stream file")
    ap.add_argument("--relabel", action="store_true",
                    help="remap vertex ids to 0..n-1 by first appearance")
    args = ap.parse_args()

    seen = set()          # canonical (min,max) edges already emitted
    relabel = {}          # original id -> contiguous id (only if --relabel)
    n_in = n_self = n_dup = n_out = 0

    def rid(x):
        if not args.relabel:
            return x
        if x not in relabel:
            relabel[x] = len(relabel)
        return relabel[x]

    with open(args.raw) as fin, open(args.out, "w") as fout:
        for line in fin:
            s = line.strip()
            if not s or s[0] in "#%":
                continue
            parts = s.replace(",", " ").split()
            if len(parts) < 2:
                continue
            try:
                u, v = int(parts[0]), int(parts[1])
            except ValueError:
                continue
            n_in += 1
            if u == v:
                n_self += 1
                continue
            key = (u, v) if u < v else (v, u)
            if key in seen:
                n_dup += 1
                continue
            seen.add(key)
            a, b = rid(u), rid(v)
            fout.write(f"{a} {b}\n")
            n_out += 1

    n_vertices = len(relabel) if args.relabel else "(unchanged ids)"
    print(f"read {n_in} raw edges -> wrote {n_out} simple undirected edges",
          file=sys.stderr)
    print(f"  dropped {n_self} self-loops, {n_dup} duplicate/reverse edges",
          file=sys.stderr)
    print(f"  vertices: {n_vertices}", file=sys.stderr)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Generate adversarial edge orderings for the order-sensitivity (E9)
experiment. For an input edge list, compute each edge's triangle
participation |N(u) cap N(v)| in the full graph, then emit two
reorderings:
  <out>.heavyfirst -- edges sorted by participation DESCENDING
                      (heavy/triangle-dense edges arrive first; the
                       threshold algorithm hits Q almost immediately,
                       stops at a tiny S, and is badly biased).
  <out>.heavylast  -- ASCENDING (triangle-dense edges arrive last).
Usage: make_adversarial_order.py <edge_file> <out_prefix>
"""
import sys
from collections import defaultdict

edge_file, out_prefix = sys.argv[1], sys.argv[2]
edges = []
adj = defaultdict(set)
with open(edge_file) as fh:
    for line in fh:
        p = line.split()
        if len(p) >= 2:
            u, v = int(p[0]), int(p[1])
            if u == v:
                continue
            edges.append((u, v))
            adj[u].add(v)
            adj[v].add(u)

part = []
for (u, v) in edges:
    a, b = adj[u], adj[v]
    if len(a) > len(b):
        a, b = b, a
    inter = sum(1 for x in a if x in b)
    part.append(inter)

order = sorted(range(len(edges)), key=lambda i: part[i])
with open(out_prefix + ".heavylast", "w") as f:
    for i in order:
        f.write(f"{edges[i][0]} {edges[i][1]}\n")
with open(out_prefix + ".heavyfirst", "w") as f:
    for i in reversed(order):
        f.write(f"{edges[i][0]} {edges[i][1]}\n")
print(f"{edge_file}: m={len(edges)}, max edge-participation={max(part)}, "
      f"wrote .heavyfirst/.heavylast to {out_prefix}")

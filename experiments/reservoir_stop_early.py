#!/usr/bin/env python3
"""Table 15 (stop-early-all) for the BILLION/HUNDRED-MILLION-edge graphs
(com-orkut, com-friendster) without loading the whole stream into memory.

In ONE streaming pass we maintain K independent reservoir samples of S edges
each (Algorithm R). Each reservoir is exactly a uniform random S-edge subset of
the stream---the same object a reservoir sampler holds when halted at S edges.
We then count the triangles in each sample (Tpre) and report, over the K
samples:
  samplers @ S (native): |Tpre - T| / T            (reports prefix count; ~1)
  + (m/S)^3 (extrap):     |Tpre*(m/S)^3 - T| / T    (the adaptive's trick)
Usage: reservoir_stop_early.py <label> <edge_file> <m> <S> <T> [K]
"""
import csv, random, sys, statistics as st
from collections import defaultdict

PB = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket"
LABEL, EF, M, S, T = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
K = int(sys.argv[6]) if len(sys.argv) > 6 else 5
OUT = f"{PB}/results/matched_space/{LABEL}_stopearly.csv"


def count_tri(edges):
    adj = defaultdict(set); t = 0
    for u, v in edges:
        a, b = (adj[u], adj[v]) if len(adj[u]) <= len(adj[v]) else (adj[v], adj[u])
        t += sum(1 for w in a if w in b)
        adj[u].add(v); adj[v].add(u)
    return t


def main():
    rngs = [random.Random(4000 + k) for k in range(K)]
    res = [[] for _ in range(K)]          # K reservoirs of <=S edges
    seen = 0
    f = open(EF)
    for line in f:
        p = line.split()
        if len(p) < 2:
            continue
        u = int(p[0]); v = int(p[1])
        if u == v:
            continue
        e = (u, v)
        seen += 1
        for k in range(K):
            if len(res[k]) < S:
                res[k].append(e)
            else:
                j = rngs[k].randint(0, seen - 1)
                if j < S:
                    res[k][j] = e
        if seen % 50_000_000 == 0:
            print(f"[{LABEL}] read {seen:,} edges", flush=True)
    print(f"[{LABEL}] pass done: read {seen:,} edges; {K} reservoirs of {S:,}", flush=True)
    scale = (M / S) ** 3
    nat, ext = [], []
    for k in range(K):
        tpre = count_tri(res[k])
        nat.append(abs(tpre - T) / T)
        ext.append(abs(tpre * scale - T) / T)
        print(f"[{LABEL}] sample {k}: Tpre={tpre:,} native={nat[-1]:.4f} extrap={ext[-1]:.4f}", flush=True)
    with open(OUT, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["graph", "m", "S", "S_frac", "native_err", "native_std", "extrap_err", "extrap_std", "K"])
        w.writerow([LABEL, M, S, round(S / M, 5), round(st.mean(nat), 4), round(st.pstdev(nat), 4),
                    round(st.mean(ext), 4), round(st.pstdev(ext), 4), K])
    print(f"[{LABEL}] DONE native={st.mean(nat):.4f} extrap={st.mean(ext):.4f} -> {OUT}", flush=True)


if __name__ == "__main__":
    main()

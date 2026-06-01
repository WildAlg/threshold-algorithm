#!/usr/bin/env python3
"""
Early-stopping experiment C: anytime WHOLE-GRAPH estimation.

After reading a fraction t of a randomly-ordered stream, how well can a
method estimate the triangle count of the WHOLE graph?

  * prefix-extrapolation (the threshold algorithm's mechanism): count
    triangles among the first t*m edges and scale by (1/t)^3. Because a
    uniform random prefix contains ~t^3 T triangles, this is an unbiased
    whole-graph estimate AT ANY t -- the algorithm can answer early.
  * graph-seen-so-far (what a reservoir/sampling estimator reports when
    queried mid-stream): the triangle count of the first t*m edges, with
    NO extrapolation. This is ~t^3 T, so it undershoots the whole-graph
    count by 1-t^3 until the stream ends (t=1).

We report mean relative error in the whole-graph count vs t, averaged
over random orders, for each real graph. The threshold algorithm rides
the prefix-extrapolation curve and AUTOMATICALLY stops at t=S/m.
"""
import csv, os, random, sys, statistics as st
from collections import defaultdict

PB = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket"
RO = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder"
OUT = f"{PB}/results/matched_space/anytime.csv"
GRAPHS = {
    "sx-superuser": dict(ef=f"{RO}/test_graphs/superuser",         T=1543161),
    "wiki-talk":    dict(ef=f"{RO}/test_graphs/wiki_test/wiki.ab", T=1014954),
    "cit-HepPh":    dict(ef=f"{RO}/test_graphs/hepph",             T=195758685),
}
FRACS = [0.005, 0.01, 0.02, 0.05, 0.10, 0.20]
TRIALS = 10


def load_edges(path):
    e, seen = [], set()
    for line in open(path):
        p = line.split()
        if len(p) < 2:
            continue
        u, v = int(p[0]), int(p[1])
        if u == v:
            continue
        k = (u, v) if u < v else (v, u)
        if k in seen:
            continue
        seen.add(k); e.append((u, v))
    return e


def count_triangles(prefix):
    """exact triangles in the induced subgraph of the prefix edge set."""
    adj = defaultdict(set)
    for u, v in prefix:
        adj[u].add(v); adj[v].add(u)
    tri = 0
    for u, v in prefix:
        if u < v:
            cu, cv = adj[u], adj[v]
            small, large = (cu, cv) if len(cu) <= len(cv) else (cv, cu)
            for w in small:
                if w in large:
                    tri += 1
    return tri // 3   # each triangle counted once per its 3 edges that are <-ordered? -> /3


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fh = open(OUT, "w", newline="")
    w = csv.DictWriter(fh, fieldnames=["graph", "frac", "extrap_err", "seenso_err", "n"])
    w.writeheader()
    for g, info in GRAPHS.items():
        edges = load_edges(info["ef"]); m = len(edges); T = info["T"]
        print(f"[{g}] m={m} T={T}", flush=True)
        for frac in FRACS:
            k = max(3, int(frac * m))
            ex, se = [], []
            for t in range(TRIALS):
                rng = random.Random(4000 + t)
                order = edges[:]; rng.shuffle(order)
                tp = count_triangles(order[:k])
                extrap = tp / (frac ** 3)            # prefix-extrapolation -> whole-graph
                seenso = tp                          # no extrapolation (graph seen so far)
                ex.append(abs(extrap - T) / T)
                se.append(abs(seenso - T) / T)
            w.writerow(dict(graph=g, frac=frac,
                            extrap_err=round(st.mean(ex), 4),
                            seenso_err=round(st.mean(se), 4), n=len(ex)))
            fh.flush()
            print(f"   t={frac:<6} extrap_err={st.mean(ex):.3f} seen-so-far_err={st.mean(se):.3f}", flush=True)
    fh.close()
    print(f"[anytime] DONE -> {OUT}", flush=True)


if __name__ == "__main__":
    main()

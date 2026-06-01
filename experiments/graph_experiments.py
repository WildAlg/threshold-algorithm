#!/usr/bin/env python3
"""Run the per-graph experiments on soc-RedditHyperlinks (reddit), the stream
not yet covered by matched-space / stream-read / natural-order. reddit:
m=124330, T=406391; adaptive operating point S=8203 (6.6%), err 0.094 (GBBS,
mult=5, Q=60). Produces, SPACE-ONLY with NO T:
  (A) matched-space: every baseline at M=S=8203          -> {LABEL}_matched.csv
  (B) stream-read sweep: fraction to reach target error  -> {LABEL}_streamread.csv
  (C) natural-order: everyone halted at the adaptive's S_nat (file order)
                                                          -> {LABEL}_natord.csv
"""
import csv, inspect, random, sys, statistics as st
from collections import defaultdict

PB = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket"
RO = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder"
sys.path.insert(0, PB)
import matched_space as MS

import sys
LABEL=sys.argv[1]; EF=sys.argv[2]; T=int(sys.argv[3]); S_OP=int(sys.argv[4]); Q_OP=int(sys.argv[5])


ADAPT_ERR=float(sys.argv[6]) if len(sys.argv)>6 else None

SKIP = {"HeavyOracle", "MV20", "Presto", "JhaBirthday", "NeighborhoodSampling", "Tonic"}
RES = f"{PB}/results/matched_space"


def count_prefix(edges):
    """exact triangle count of an edge list (undirected simple)."""
    adj = defaultdict(set); t = 0
    for u, v in edges:
        a, b = (adj[u], adj[v]) if len(adj[u]) <= len(adj[v]) else (adj[v], adj[u])
        t += sum(1 for w in a if w in b)
        adj[u].add(v); adj[v].add(u)
    return t


def main():
    edges = MS.load_edges(EF); m = len(edges)
    n = len({x for e in edges for x in e})
    print(f"[reddit] m={m} n={n} T={T} S_OP={S_OP} ({S_OP/m:.4f})", flush=True)

    import os
    # ---------- (A) matched-space: every baseline at M=S_OP, no T ----------
    if not os.environ.get("SR_NAT_ONLY"):     # skip the slow single-process matched on huge graphs
      with open(f"{RES}/{LABEL}_matched.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["graph", "S", "S_frac", "baseline", "mean_err", "std_err", "n", "note"])
        w.writerow([LABEL, S_OP, round(S_OP/m, 4), "Adaptive(threshold)", ADAPT_ERR, "", "", "GBBS mult=5"])
        for name, fn in sorted(MS.BASELINES.items()):
            if name in SKIP:
                continue
            takes_ctx = "ctx" in inspect.signature(fn).parameters
            r = MS.run_baseline((name, fn, takes_ctx, edges, S_OP, T, n, MS.TRIALS))
            w.writerow([LABEL, S_OP, round(S_OP/m, 4), r["baseline"], r["mean_err"], r["std_err"], r["n"], r["note"]])
            fh.flush(); print(f"  [A] {r['baseline']:20s} err={r['mean_err']} {r.get('note','')}", flush=True)

    # ---------- (B) stream-read sweep (random order) ----------
    NGRID = 200; EPS = [0.20, 0.10, 0.05]; TR = 5
    grid_k = sorted(set(max(1, min(m, round(k/NGRID*m))) for k in range(1, NGRID+1)))
    nat = defaultdict(list); ext = defaultdict(list)
    for t in range(TR):
        rng = random.Random(9000+t); order = edges[:]; rng.shuffle(order)
        adj = defaultdict(set); tri = 0; gi = 0; cur = []
        for i, (u, v) in enumerate(order, 1):
            a, b = (adj[u], adj[v]) if len(adj[u]) <= len(adj[v]) else (adj[v], adj[u])
            tri += sum(1 for w in a if w in b); adj[u].add(v); adj[v].add(u)
            while gi < len(grid_k) and grid_k[gi] == i:
                cur.append(tri); gi += 1
        for k, tk in zip(grid_k, cur):
            f = k/m; nat[k].append(abs(tk-T)/T); ext[k].append(abs(tk*(1.0/f)**3 - T)/T)
        print(f"  [B] stream-read trial {t+1}/{TR}", flush=True)
    natm = {k/m: st.mean(nat[k]) for k in grid_k}; extm = {k/m: st.mean(ext[k]) for k in grid_k}
    fs = sorted(natm)
    with open(f"{RES}/{LABEL}_streamread.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["graph", "eps", "adaptive_frac", "adaptive_err", "reservoir_native_frac", "reservoir_extrap_frac"])
        for eps in EPS:
            nf = next((f for f in fs if natm[f] <= eps), None)
            ef_ = next((f for f in fs if extm[f] <= eps), None)
            w.writerow([LABEL, eps, round(S_OP/m, 4), ADAPT_ERR,
                        round(nf, 4) if nf else "", round(ef_, 4) if ef_ else ""])
            print(f"  [B] eps={eps}: adaptive reads {S_OP/m:.3f}, native {nf}, extrap {ef_}", flush=True)

    # ---------- (C) natural-order: halt all at the adaptive's S_nat (file order) ----------
    adj = defaultdict(set); tri = 0; S_nat = m
    for i, (u, v) in enumerate(edges, 1):     # natural (file) order
        a, b = (adj[u], adj[v]) if len(adj[u]) <= len(adj[v]) else (adj[v], adj[u])
        tri += sum(1 for w in a if w in b); adj[u].add(v); adj[v].add(u)
        if tri >= Q_OP:
            S_nat = i; tpre = tri; break
    else:
        tpre = tri
    scale = (m/S_nat)**3
    with open(f"{RES}/{LABEL}_natord.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["graph", "m", "S_nat", "S_frac", "Q", "method", "mean_err", "std_err", "note"])
        w.writerow([LABEL, m, S_nat, round(S_nat/m, 5), Q_OP, "Adaptive (ours)",
                    round(abs(tpre*scale - T)/T, 4), "", "stops at Q, extrapolates"])
        prefix = edges[:S_nat]; ctx = {"T": 0, "n": int(n), "edge_tri": None}
        for name, fn in sorted(MS.BASELINES.items()):
            if name in SKIP:
                continue
            takes_ctx = "ctx" in inspect.signature(fn).parameters
            try:
                est = fn(prefix, S_nat, random.Random(12345), ctx) if takes_ctx else fn(prefix, S_nat, random.Random(12345))
                if est and est > 0:
                    w.writerow([LABEL, m, S_nat, round(S_nat/m, 5), Q_OP, name,
                                round(abs(est-T)/T, 4), round(abs(est*scale-T)/T, 4), "native|extrap"])
            except Exception as e:
                w.writerow([LABEL, m, S_nat, round(S_nat/m, 5), Q_OP, name, "", "", f"err:{type(e).__name__}"])
        print(f"  [C] natural-order: S_nat={S_nat} ({S_nat/m:.4f}) tpre={tpre}", flush=True)
    print("[reddit] DONE", flush=True)


if __name__ == "__main__":
    main()

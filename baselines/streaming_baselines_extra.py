"""Additional streaming triangle-counting baselines.

Adds baselines that are referenced in the two triangle-counting
submissions or in the canonical VLDB Scalable Data Science triangle-
counting literature but were missing from streaming_baselines.py:

  MV20             McGregor & Vorotnikova (2020). The random-order
                   algorithm with O(m / T^{1/3} polylog n) space — the
                   *headline baseline* of the threshold paper.
  MVV16            McGregor, Vorotnikova & Vu (PODS 2016). The
                   arbitrary-order O(m / sqrt(T) polylog n) algorithm.
                   Implemented per the simple-sample-and-count variant
                   from Algorithm 1 of the paper.
  Doulion          Tsourakakis, Kang, Miller, Faloutsos (KDD 2009).
                   Edge sparsification + exact counting + cubic rescale.
  TriangleSparsifier  Tsourakakis, Kolountzakis, Miller (2011).
                   Refinement of Doulion with the theoretically-
                   justified sampling rate p = max(M/|E|, c·log(n)/sqrt(T)).
  HeavyOracle      Chen, Indyk, Liaw, Liu, Vakilian (ICLR 2022).
                   Heavy/light decomposition: keep all heavy edges
                   deterministically, sample light edges with rate p,
                   correct for missing edges by their per-edge oracle
                   value. Uses the *true* per-edge triangle count as
                   the oracle (best-case predictor).
  WedgeSampling    Seshadhri, Pinar, Kolda (Internet Math. 2013).
                   Sample wedges uniformly from the wedge distribution,
                   estimate triangle count by (closed-wedge fraction)
                   times total wedge count divided by 3.
  Presto           Boldrin & Vandin (2023). The waiting-room + heavy-
                   edge buffer + light-edge reservoir algorithm
                   without the MinDegree predictor (this is the
                   non-prediction-augmented ancestor of Tonic).

Each baseline matches the signature ``algo(edges, M, rng, ctx=None)``
where ``ctx`` is a dict carrying expensive precomputations (T,
per-edge oracle, vertex count) that we compute once per graph and
share across (frac, trial). This keeps wall-clock comparable to the
rest of the harness, which spends its time inside the algorithm.

Output is the same CSV format as streaming_baselines.py.
"""

import argparse
import json
import math
import os
import random
import sys
import time
from collections import defaultdict

import numpy as np

# Reuse the canonical edge loader + ground-truth routine from the
# in-tree harness so that any future fixes propagate.
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from streaming_baselines import (  # type: ignore
    load_edges,
    ground_truth_triangles,
    _count_triangles_in_adj,
    degrees_and_adj_from_sample,
)


# ---------------------------------------------------------------------------
# Precomputed context
# ---------------------------------------------------------------------------

def build_context(edges, T):
    """Compute per-graph quantities used by the heavy-oracle and MV20
    baselines. Done once per graph (not per trial), shared across (frac,
    trial) cells via ``ctx``.

    Returns a dict with:
      'n'           number of distinct vertices
      'T'           triangle count
      'edge_tri'    dict edge -> triangle-participation count
                    (canonical edge with u < v)
    """
    adj = defaultdict(set)
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)
    n = len(adj)

    edge_tri = {}
    for u, v in edges:
        a, b = (u, v) if u < v else (v, u)
        common = adj[a] & adj[b]
        edge_tri[(a, b)] = len(common)

    return {"n": n, "T": int(T), "edge_tri": edge_tri}


def _canon(u, v):
    return (u, v) if u < v else (v, u)


# ---------------------------------------------------------------------------
# Baselines
# ---------------------------------------------------------------------------

def doulion(edges, M, rng, ctx=None):
    """Doulion (KDD 2009): keep each edge independently with prob p =
    M/|E|, count triangles exactly in the sparsifier, return count/p^3.
    """
    m = len(edges)
    if m == 0:
        return 0.0
    p = min(1.0, M / float(m))
    if p <= 0:
        return 0.0
    sample = [e for e in edges if rng.random() < p]
    if not sample:
        return 0.0
    adj = degrees_and_adj_from_sample(sample)
    cnt = _count_triangles_in_adj(sample, adj)
    return cnt / (p ** 3)


def triangle_sparsifier(edges, M, rng, ctx=None):
    """Triangle Sparsifier (TKM 2011): like Doulion but uses the
    sampling rate max(M/|E|, c·log(n)/sqrt(T)) prescribed by the
    Tsourakakis-Kolountzakis-Miller concentration analysis. Requires
    ctx['T'] and ctx['n'].
    """
    m = len(edges)
    if m == 0:
        return 0.0
    p_space = M / float(m)
    p = min(1.0, p_space)
    if ctx is not None and ctx.get("T", 0) > 0 and ctx.get("n", 0) > 1:
        c = 1.0  # constant from the analysis
        p_theory = c * math.log(max(ctx["n"], 2)) / math.sqrt(ctx["T"])
        p = max(p, p_theory)
        p = min(1.0, p)
    if p <= 0:
        return 0.0
    sample = [e for e in edges if rng.random() < p]
    if not sample:
        return 0.0
    adj = degrees_and_adj_from_sample(sample)
    cnt = _count_triangles_in_adj(sample, adj)
    return cnt / (p ** 3)


def mvv16(edges, M, rng, ctx=None):
    """MVV16: Algorithm 1 of McGregor-Vorotnikova-Vu (PODS 2016).

    The algorithm is the static edge-sampling estimator: include each
    arriving edge independently with probability p, count triangles
    fully inside the sample, return count/p^3. The PODS analysis sets
    p = c · m / (M · sqrt(T)) to obtain O(m polylog n / sqrt(T)) space.
    In our harness we are given a fixed space budget M, so we use the
    space-feasible rate p = M/|E| (smaller of the two whenever
    p_theory > p_space). This is the bound-achieving setting.
    """
    m = len(edges)
    if m == 0:
        return 0.0
    p = min(1.0, M / float(m))
    if p <= 0:
        return 0.0
    sample = [e for e in edges if rng.random() < p]
    if not sample:
        return 0.0
    adj = degrees_and_adj_from_sample(sample)
    cnt = _count_triangles_in_adj(sample, adj)
    return cnt / (p ** 3)


def wedge_sampling(edges, M, rng, ctx=None):
    """Seshadhri-Pinar-Kolda (Internet Math. 2013): wedge sampling.

    Memory budget M is the number of wedges sampled. Read the graph,
    compute the wedge distribution, sample M wedges, return
    (#closed wedges / M) * W / 3 where W is total wedge count.
    """
    m = len(edges)
    if m == 0:
        return 0.0
    adj = defaultdict(set)
    for u, v in edges:
        adj[u].add(v); adj[v].add(u)
    verts = list(adj.keys())
    degs = [len(adj[v]) for v in verts]
    # Total wedges W = sum_v C(d_v, 2)
    W = sum(d * (d - 1) // 2 for d in degs)
    if W == 0:
        return 0.0
    # Sample M wedges proportional to C(d_v, 2)
    # Build cumulative weights once.
    weights = [d * (d - 1) / 2.0 for d in degs]
    total = float(W)
    # Inverse-CDF sample
    cum = []
    s = 0.0
    for w in weights:
        s += w / total
        cum.append(s)
    closed = 0
    n_samples = max(1, int(M))
    for _ in range(n_samples):
        r = rng.random()
        # Linear search; fast enough for our M sizes (<= 0.2|E| <= ~6e5).
        lo, hi = 0, len(cum) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if cum[mid] < r:
                lo = mid + 1
            else:
                hi = mid
        v = verts[lo]
        nbrs = list(adj[v])
        if len(nbrs) < 2:
            continue
        i = rng.randrange(len(nbrs))
        j = rng.randrange(len(nbrs) - 1)
        if j >= i:
            j += 1
        a, b = nbrs[i], nbrs[j]
        if b in adj[a]:
            closed += 1
    return (closed / float(n_samples)) * W / 3.0


def heavy_oracle(edges, M, rng, ctx=None):
    """Chen-Indyk-Liaw-Liu-Vakilian (ICLR 2022) heavy oracle.

    Best-case-predictor variant: use the *true* per-edge triangle
    participation as the oracle. Heavy = participates in >= T^{2/3}
    triangles. Keep all heavy edges deterministically; sample light
    edges with probability p chosen so that |heavy| + p*|light| <= M.

    Estimator: walk the kept edges, build adj. For each triangle
    closed in adj, count its light edges k_L and reweight by 1/p^{k_L}.
    """
    if ctx is None or "edge_tri" not in ctx or ctx.get("T", 0) <= 0:
        # Without an oracle this reduces to no-op; fall back to Doulion.
        return doulion(edges, M, rng)

    T = ctx["T"]
    tau = T ** (2.0 / 3.0)
    edge_tri = ctx["edge_tri"]

    heavy = set()
    light_list = []
    for u, v in edges:
        e = _canon(u, v)
        if edge_tri.get(e, 0) >= tau:
            heavy.add(e)
        else:
            light_list.append(e)

    if not light_list:
        # Everything is heavy: kept exactly.
        adj = defaultdict(set)
        for u, v in heavy:
            adj[u].add(v); adj[v].add(u)
        # All edges heavy => k_L = 0 for every triangle => weight 1.
        # Count triangles directly.
        tris = 0
        for u, v in heavy:
            tris += len(adj[u] & adj[v])
        return tris / 3.0

    nH = len(heavy)
    if nH >= M:
        # Already past budget — keep heavy only.
        p = 0.0
    else:
        p = (M - nH) / float(len(light_list))
        p = min(1.0, max(0.0, p))

    kept_light = set()
    if p > 0.0:
        for e in light_list:
            if rng.random() < p:
                kept_light.add(e)

    # Build adj over heavy + kept_light, with edge-type marker.
    is_heavy = {}
    adj = defaultdict(set)
    for e in heavy:
        u, v = e
        adj[u].add(v); adj[v].add(u)
        is_heavy[e] = True
    for e in kept_light:
        u, v = e
        adj[u].add(v); adj[v].add(u)
        is_heavy[e] = False

    # Enumerate triangles via vertex ordering to avoid triple-counting.
    order = {v: i for i, v in enumerate(adj.keys())}
    total = 0.0
    for u in adj:
        for v in adj[u]:
            if order[v] <= order[u]:
                continue
            for w in adj[u]:
                if order[w] <= order[v]:
                    continue
                if w in adj[v]:
                    # Triangle (u, v, w). Classify each of the three edges.
                    e1 = _canon(u, v)
                    e2 = _canon(u, w)
                    e3 = _canon(v, w)
                    k_L = (not is_heavy[e1]) + (not is_heavy[e2]) + (not is_heavy[e3])
                    if k_L == 0:
                        total += 1.0
                    else:
                        if p <= 0.0:
                            # Should not happen — triangle has light edges
                            # but p=0 means light edges weren't kept. Skip.
                            continue
                        total += 1.0 / (p ** k_L)
    return total


def presto(edges, M, rng, ctx=None):
    """Boldrin-Vandin (2023) non-prediction variant: waiting-room +
    heavy-edge buffer + light-edge reservoir. Without a predictor the
    heavy buffer holds edges whose observed common-neighbor count
    upon arrival exceeds the median of the reservoir.

    Defaults: alpha=0.05 waiting room (size alpha*M), beta=0.2 heavy
    buffer (size beta*M), remainder reservoir.
    """
    alpha = 0.05
    beta = 0.2
    M_w = max(1, int(round(alpha * M)))
    M_h = max(1, int(round(beta * M)))
    M_r = max(1, M - M_w - M_h)

    waiting = []     # FIFO waiting room
    heavy = []       # heavy-buffer (kept once popped from waiting)
    reservoir = []   # standard Triest reservoir
    adj = defaultdict(set)
    in_kept = {}     # edge -> 'h' | 'r'
    tau = 0.0

    def evict(e):
        u, v = e
        adj[u].discard(v); adj[v].discard(u)
        in_kept.pop(e, None)

    def insert(e, where):
        u, v = e
        adj[u].add(v); adj[v].add(u)
        in_kept[e] = where

    t = 0
    for u, v in edges:
        e = _canon(u, v)
        t += 1
        # Count triangles formed by this arrival (weighted later).
        cn = len(adj[u] & adj[v])
        tau += cn * max(1.0, (t - 1) * (t - 2) / float(M * (M - 1))) if t > 2 else cn

        # First fill the waiting room.
        if len(waiting) < M_w:
            waiting.append(e)
            insert(e, "r")
            continue

        # Eject oldest from waiting room and decide whether it goes into
        # heavy buffer (if its cn at ejection time is high) or reservoir.
        e_out = waiting.pop(0)
        waiting.append(e)
        insert(e, "r")

        # Pop e_out from being "in waiting" — but we want it in heavy or
        # reservoir if it carries triangles. We approximate "heavy" by
        # current common-neighbor count of e_out.
        u_o, v_o = e_out
        score = len(adj[u_o] & adj[v_o])
        if len(heavy) < M_h:
            heavy.append((e_out, score))
        else:
            # Replace minimum-score in heavy if e_out is heavier.
            min_idx = min(range(len(heavy)), key=lambda i: heavy[i][1])
            if score > heavy[min_idx][1]:
                old_e, _ = heavy[min_idx]
                heavy[min_idx] = (e_out, score)
                # Try to keep old_e in reservoir if there is space.
                if len(reservoir) < M_r:
                    reservoir.append(old_e)
                else:
                    if rng.random() < M_r / float(t):
                        rep = rng.randrange(M_r)
                        evict(reservoir[rep])
                        reservoir[rep] = old_e
                        insert(old_e, "r")
                    else:
                        evict(old_e)
            else:
                # Push e_out to reservoir.
                if len(reservoir) < M_r:
                    reservoir.append(e_out)
                else:
                    if rng.random() < M_r / float(t):
                        rep = rng.randrange(M_r)
                        evict(reservoir[rep])
                        reservoir[rep] = e_out
                        insert(e_out, "r")
                    else:
                        evict(e_out)
    return tau


def mv20(edges, M, rng, ctx=None):
    """McGregor & Vorotnikova (2020) random-order triangle counting.

    Ported from the repo's stand-alone mv20.py + helper.py routines.
    Requires ctx['T'] (true triangle count) and ctx['n'] (vertex
    count) — both are precomputed once per graph by build_context.

    On a random-order stream of m edges with space M, the algorithm
    sets:
        i   = log2(100 n log n / M)
        p_i = 100 log n / 2^i
        q   = 2^i / sqrt(T)
    and:
      - samples each vertex independently with prob p_i to form V_s
      - lets O = first q*m edges that touch V_s (the "oracle prefix")
      - lets S = first M edges (the space-budget prefix)
      - classifies each later arrival as heavy or light according to
        its triangle count inside the oracle, and combines estimates.
    """
    if ctx is None or ctx.get("T", 0) <= 0:
        raise RuntimeError("mv20 requires ctx with T and n")

    m = len(edges)
    T = ctx["T"]
    n = ctx["n"]
    if n < 2 or m == 0:
        return 0.0

    logn = math.log2(max(n, 2))
    i = math.log2(max(1.0, (100.0 * n * logn) / max(M, 1)))
    pow_i = 2 ** i
    p_i = min(1.0, (100.0 * logn) / pow_i)
    q = min(1.0, pow_i / math.sqrt(max(T, 1)))

    # Sample vertices.
    sampled = set()
    # We need to know which vertices exist; reuse ctx['edge_tri'] for the
    # vertex set if available, else derive.
    if ctx.get("edge_tri") is not None:
        verts = set()
        for (a, b) in ctx["edge_tri"].keys():
            verts.add(a); verts.add(b)
    else:
        verts = set()
        for u, v in edges:
            verts.add(u); verts.add(v)
    for v in verts:
        if rng.random() < p_i:
            sampled.add(v)

    # Build the oracle prefix O: the first q*m edges that touch a sampled vertex.
    O_size_cap = max(1, int(q * m))
    O = []
    O_set = set()
    for u, v in edges:
        if u in sampled or v in sampled:
            e = _canon(u, v)
            if e not in O_set:
                O.append(e); O_set.add(e)
                if len(O) >= O_size_cap:
                    break

    # Build adj from the full stream (the MV20 paper assumes we can
    # later look up incident-via-O triangles; algorithmically the
    # stream provides them on the fly. For the offline implementation
    # we materialize the full adj).
    adj_full = defaultdict(set)
    for u, v in edges:
        adj_full[u].add(v); adj_full[v].add(u)

    # S = first M edges of the (already shuffled) stream.
    S = edges[: max(1, M)]
    S_set = set(_canon(u, v) for (u, v) in S)
    r = len(S) / float(m)

    # For each edge e in S, decide light/heavy by counting incident
    # triangles with both endpoints in O.
    cutoff = p_i * math.sqrt(max(T, 1))

    def incident_in(e, kept):
        u, v = e
        cn = adj_full[u] & adj_full[v]
        c = 0
        for w in cn:
            if _canon(u, w) in kept and _canon(v, w) in kept:
                c += 1
        return c

    oracle_count = {}
    S_light = set()
    for e in S:
        eC = _canon(*e)
        t = incident_in(eC, O_set)
        oracle_count[eC] = t
        if t < cutoff:
            S_light.add(eC)

    # MV20 main estimator
    count = 0.0
    for j, (u, v) in enumerate(edges):
        eC = _canon(u, v)
        # Determine category
        if eC in S_set and oracle_count.get(eC, 0) < cutoff:
            inc_t = incident_in(eC, S_light)
            count += (1.0 / (3.0 * (r ** 2))) * inc_t
        else:
            cat = incident_in(eC, O_set)
            if cat < cutoff:
                inc_t = incident_in(eC, S_light)
                count += (1.0 / (3.0 * (r ** 2))) * inc_t
            else:
                # Heavy: contribute only after the oracle prefix.
                if j > q * m and p_i > 0:
                    nbr = adj_full[u] & adj_full[v]
                    t0 = t1 = t2 = 0
                    for w in nbr:
                        e1, e2 = _canon(u, w), _canon(v, w)
                        if e1 in O_set and e2 in O_set:
                            score = (oracle_count.get(e1, 0) > cutoff) + \
                                    (oracle_count.get(e2, 0) > cutoff)
                            if score == 0:
                                t0 += 1
                            elif score == 1:
                                t1 += 1
                            else:
                                t2 += 1
                    if t0 + t1 + t2 >= cutoff:
                        count += (1.0 / p_i) * (t0 + t1 / 2.0 + t2 / 3.0)
    return count


EXTRA_BASELINES = {
    "MV20": mv20,
    "MVV16": mvv16,
    "Doulion": doulion,
    "TriangleSparsifier": triangle_sparsifier,
    "HeavyOracle": heavy_oracle,
    "WedgeSampling": wedge_sampling,
    "Presto": presto,
}


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser()
    p.add_argument("edges_dir")
    p.add_argument("out_csv")
    p.add_argument("--trials", type=int, default=10)
    p.add_argument("--space", type=str,
                   default="0.001,0.005,0.01,0.02,0.05,0.10,0.15,0.20")
    p.add_argument("--baselines", type=str,
                   default=",".join(EXTRA_BASELINES.keys()))
    p.add_argument("--counts", type=str, default=None)
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()

    space_fracs = [float(x) for x in args.space.split(",")]
    selected = [b.strip() for b in args.baselines.split(",") if b.strip()]
    for b in selected:
        if b not in EXTRA_BASELINES:
            print(f"unknown baseline: {b} (choose from {list(EXTRA_BASELINES)})",
                  file=sys.stderr)
            sys.exit(2)

    truth_map = {}
    if args.counts and os.path.exists(args.counts):
        with open(args.counts) as fh:
            truth_map = json.load(fh)

    os.makedirs(os.path.dirname(args.out_csv) or ".", exist_ok=True)
    with open(args.out_csv, "w") as fh:
        fh.write("file, baseline, space_frac, mean_err, std_err, max_err, "
                 "min_err, mean_time_s, std_time_s, |E|, T, errors..., times...\n")

        for fname in sorted(os.listdir(args.edges_dir)):
            path = os.path.join(args.edges_dir, fname)
            if not os.path.isfile(path):
                continue
            if fname.endswith((".csv", ".json", ".pt", ".md")):
                continue
            try:
                edges = load_edges(path)
            except ValueError as e:
                print(f"skip {fname}: {e}")
                continue
            if not edges:
                print(f"skip {fname}: no edges")
                continue

            if fname in truth_map:
                T = int(truth_map[fname])
            else:
                print(f"computing ground truth for {fname} ...")
                T = ground_truth_triangles(edges)
            print(f"{fname}: |E|={len(edges)}, T={T}")
            if T <= 0:
                print(f"skip {fname}: T={T}")
                continue

            print(f"  building context (per-edge triangle oracle, vertex count) ...")
            t_ctx0 = time.perf_counter()
            ctx = build_context(edges, T)
            t_ctx = time.perf_counter() - t_ctx0
            print(f"  ctx built in {t_ctx:.1f}s: n={ctx['n']}, "
                  f"|edge_tri|={len(ctx['edge_tri'])}")

            for frac in space_fracs:
                M = max(1, math.ceil(frac * len(edges)))
                for name in selected:
                    algo = EXTRA_BASELINES[name]
                    errs = []
                    times = []
                    for trial in range(args.trials):
                        rng = random.Random(args.seed * 1000003
                                            + hash((name, frac, trial))
                                            % 10_000_019)
                        shuffled = edges[:]
                        rng.shuffle(shuffled)
                        t0 = time.perf_counter()
                        est = algo(shuffled, M, rng, ctx=ctx)
                        t1 = time.perf_counter()
                        errs.append(abs(1.0 - est / T))
                        times.append(t1 - t0)
                    err_arr = np.array(errs)
                    time_arr = np.array(times)
                    row = [
                        fname, name, f"{frac:.4f}",
                        f"{err_arr.mean():.6f}",
                        f"{err_arr.std(ddof=1) if err_arr.size > 1 else 0.0:.6f}",
                        f"{err_arr.max():.6f}", f"{err_arr.min():.6f}",
                        f"{time_arr.mean():.6f}",
                        f"{time_arr.std(ddof=1) if time_arr.size > 1 else 0.0:.6f}",
                        str(len(edges)), str(T),
                    ]
                    row.extend(f"{e:.6f}" for e in err_arr)
                    row.extend(f"{x:.6f}" for x in time_arr)
                    fh.write(", ".join(row) + "\n")
                    fh.flush()
                    print(f"  {name:22s} frac={frac:.3f} "
                          f"err={err_arr.mean():.4f}±"
                          f"{err_arr.std(ddof=1) if err_arr.size>1 else 0:.4f} "
                          f"time={time_arr.mean()*1000:.1f}ms")

    print(f"wrote {args.out_csv}")


if __name__ == "__main__":
    main()

"""
Streaming triangle-counting baselines on raw edge streams.

Mirrors the mv20.py / heavy-oracle-cycle.py style: iterate files in a
directory of raw edge-list graphs (one "u v" per line), run each baseline
at a sweep of space fractions, average relative error over N trials, and
write one CSV row per (file, baseline, space-fraction).

Baselines implemented
---------------------
  NaiveScale     Count triangles in a reservoir-style prefix of `space`
                 edges, then return count * (|E|/space)^3. A cheap
                 streaming reference that matches the "cubic scaling"
                 extrapolation used implicitly in ml_baselines.py.
  TriestBase     Stefani, Epasto, Riondato, Upfal, "TRIEST: Counting Local
                 and Global Triangles in Fully-Dynamic Streams with
                 Fixed Memory Size" (KDD'16 / TKDD'17). Reservoir
                 sampling with global counter.
  TriestImpr     The improved variant from the same paper: counts on
                 arrival with weight max(1, (t-1)(t-2)/(M(M-1))); never
                 undo on eviction.
  MascotC        Lim & Kang, "MASCOT: Memory-efficient and Accurate
                 Sampling for Counting Local Triangles in Graph Streams"
                 (KDD'15). Constant-probability edge sampling, scale
                 triangle count by 1/p^3.
  MascotI        Same paper §3.3, "Incident" variant: on arrival count
                 closing triangles via the current sample and add 1/p^2
                 per triangle, then flip a p-biased coin to admit the
                 edge into the sample.
  ColorfulTC     Pagh & Tsourakakis, "Colorful Triangle Counting and a
                 MapReduce Implementation" (2012). Vertex coloring in
                 N = ceil(|E|/M) buckets, keep only monochromatic edges,
                 count exactly, scale by N^2.
  BuriolPODS     Buriol, Frahling, Leonardi, Marchetti-Spaccamela,
                 Sohler, "Counting triangles in data streams" (PODS
                 2006). M independent triads (t, (u,v), w): count 1 if
                 both (u,w) and (v,w) arrive after position t; scale by
                 m * (n - 2) / M.
  ThinkDAcc      Shin, Hammoud, Lee, Oh, Faloutsos, "Think Before You
                 Discard: Accurate Triangle Counting in Graph Streams
                 with Deletions" (PKDD'18). Fast/accurate variant, here
                 the insertion-only specialization.
  NeighborhoodSampling  Pavan, Tangwongsan, Tirthapura, Wu, "Counting
                 and Sampling Triangles from a Graph Stream" (VLDB'13).
                 r-copy neighborhood sampler, scaled estimator.
  JhaBirthday    Jha, Seshadhri, Pinar, "A Space-Efficient Streaming
                 Algorithm for Estimating Transitivity and Triangle
                 Counts Using the Birthday Paradox" (KDD'13 / TKDD'15).
  GreatI         Wu, Wu, Cheuk, Chan, Lu, "GREAT: Generalized Reservoir
                 Sampling based Triangle Counting Estimation over
                 Streaming Graphs" (PVLDB vol.18 no.7, 2025). GRS
                 reservoir, variant I (sampling prob (1-alpha)^r).
  GreatII        Same paper, variant II (sampling prob k/t).
  GreatPlus      Same paper, GREAT+ adaptive-alpha variant driven by
                 the computational-round-interval average (z=0.25 by
                 default, alpha floored at 0.1, capped at 0.5).
  Tonic          Boldrin & Vandin, "Fast and Accurate Triangle Counting
                 in Graph Streams Using Predictions" (ICDM'24).
                 Waiting-room + heavy-edge buffer + light-edge reservoir,
                 with an in-stream MinDegreePredictor
                 (OH({u,v}) = min(deg(u), deg(v))) computed on a pre-pass
                 over the edge file. Defaults alpha=0.05, beta=0.2 per
                 the paper's Section 5.2.

Usage
-----
    python3 streaming_baselines.py <raw_edges_dir> <out_csv>
           [--trials 10] [--space "0.01,0.02,0.03,0.05,0.09"]
           [--baselines TriestBase,TriestImpr,MascotC,NeighborhoodSampling,JhaBirthday,ThinkDAcc,NaiveScale]
           [--counts counts.json]   # optional, to skip ground-truth recomputation
           [--seed 1]

Each file in <raw_edges_dir> is expected to be a whitespace-separated
edge list "u v\\n". Ground-truth triangle counts are computed once per
file (on a deduplicated adjacency list) unless a counts.json file is
supplied, matching mv20.py's hard-coded dict.

Output CSV header:
    file, baseline, space_frac, mean_rel_err, std_rel_err, max, min,
    per-trial errors...

Example
-------
    python3 streaming_baselines.py raw_edges/ results/streaming.csv \\
        --trials 10 --space "0.01,0.02,0.03,0.05,0.09" --seed 1
"""

import argparse
import bisect
import hashlib
import json
import math
import os
import random
import statistics
import sys
import time
from collections import defaultdict, deque

import numpy as np


# ---------------------------------------------------------------------------
# Ground-truth triangle counting (offline, uses full adjacency)
# ---------------------------------------------------------------------------

def load_edges(path):
    edges = []
    seen = set()
    with open(path) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) < 2:
                continue
            u, v = int(parts[0]), int(parts[1])
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            if key in seen:
                continue
            seen.add(key)
            edges.append((u, v))
    return edges


def ground_truth_triangles(edges):
    adj = defaultdict(set)
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)
    # Enumerate via ordering trick: each triangle counted once.
    order = {v: i for i, v in enumerate(adj.keys())}
    count = 0
    for u, v in edges:
        if order[u] < order[v]:
            a, b = u, v
        else:
            a, b = v, u
        nu = adj[a]
        nv = adj[b]
        small, large = (nu, nv) if len(nu) <= len(nv) else (nv, nu)
        for w in small:
            if order[w] > order[b] and w in large:
                count += 1
    return count


def degrees_and_adj_from_sample(sample_edges):
    adj = defaultdict(set)
    for u, v in sample_edges:
        adj[u].add(v)
        adj[v].add(u)
    return adj


# ---------------------------------------------------------------------------
# Baselines
# ---------------------------------------------------------------------------

def _count_triangles_in_adj(edges, adj):
    # Sum over edges of common-neighbor count; each triangle counted thrice.
    total = 0
    for u, v in edges:
        total += len(adj[u] & adj[v])
    return total // 3


def naive_scale(edges, M, rng):
    """Count triangles in the first M edges, extrapolate by (|E|/M)^3."""
    prefix = edges[:M]
    if not prefix:
        return 0.0
    adj = degrees_and_adj_from_sample(prefix)
    count = _count_triangles_in_adj(prefix, adj)
    scale = (len(edges) / float(len(prefix))) ** 3
    return count * scale


def triest_base(edges, M, rng):
    """Reservoir sampling estimator (Stefani et al., TKDD'17).

    Maintain sample of exactly M edges and a running count tau of
    triangles fully contained in the sample. Returns xi * tau where
    xi = max(1, t(t-1)(t-2)/(M(M-1)(M-2))).
    """
    sample = []
    adj = defaultdict(set)
    tau = 0
    t = 0
    for u, v in edges:
        t += 1
        if t <= M:
            tau += len(adj[u] & adj[v])
            sample.append((u, v))
            adj[u].add(v); adj[v].add(u)
        else:
            if rng.random() < M / t:
                idx = rng.randrange(M)
                eu, ev = sample[idx]
                adj[eu].discard(ev); adj[ev].discard(eu)
                tau -= len(adj[eu] & adj[ev])
                tau += len(adj[u] & adj[v])
                sample[idx] = (u, v)
                adj[u].add(v); adj[v].add(u)
    if t <= M:
        return float(tau)
    xi = max(1.0, (t * (t - 1) * (t - 2)) / (M * (M - 1) * (M - 2)))
    return xi * tau


def triest_impr(edges, M, rng):
    """Improved TRIEST: count on arrival with weight, never un-count (Stefani et al.)."""
    sample = []
    adj = defaultdict(set)
    tau = 0.0
    t = 0
    for u, v in edges:
        t += 1
        # Count on arrival against current sample, weighted
        eta = max(1.0, ((t - 1) * (t - 2)) / (M * (M - 1))) if t > 2 else 1.0
        common = adj[u] & adj[v]
        tau += eta * len(common)

        if t <= M:
            sample.append((u, v))
            adj[u].add(v); adj[v].add(u)
        else:
            if rng.random() < M / t:
                idx = rng.randrange(M)
                eu, ev = sample[idx]
                adj[eu].discard(ev); adj[ev].discard(eu)
                sample[idx] = (u, v)
                adj[u].add(v); adj[v].add(u)
    return tau


def mascot_c(edges, M, rng):
    """MASCOT-C: Bernoulli edge sampling at rate p = M/|E|, scale by 1/p^3."""
    if len(edges) == 0:
        return 0.0
    p = M / float(len(edges))
    if p <= 0:
        return 0.0
    sample = [e for e in edges if rng.random() < p]
    if not sample:
        return 0.0
    adj = degrees_and_adj_from_sample(sample)
    count = _count_triangles_in_adj(sample, adj)
    return count / (p ** 3)


def mascot_i(edges, M, rng):
    """MASCOT-I (Lim & Kang, KDD'15 §3.3): "Incident" variant.

    Fixed Bernoulli rate p = M/|E|. On each arriving edge (u, v) we
    count triangles closed through two previously-sampled edges and
    add 1/p^2 per triangle (unbiased: each triangle closes with its
    last arriving edge, the other two are i.i.d. sampled with prob p
    each). Then the new edge itself is kept with probability p. No
    back-counting is needed, so MASCOT-I is lighter than MASCOT-A.
    """
    if len(edges) == 0:
        return 0.0
    p = M / float(len(edges))
    if p <= 0:
        return 0.0
    adj = defaultdict(set)
    tau = 0.0
    inv_p2 = 1.0 / (p * p)
    for u, v in edges:
        common = adj[u] & adj[v]
        if common:
            tau += len(common) * inv_p2
        if rng.random() < p:
            adj[u].add(v); adj[v].add(u)
    return tau


def colorful_tc(edges, M, rng, N=None):
    """Colorful Triangle Counting (Pagh & Tsourakakis, 2012).

    Color every vertex uniformly in {0,...,N-1}, keep only monochromatic
    edges (both endpoints same color). Count triangles exactly on the
    kept subgraph, multiply by N^2. We choose N = ceil(|E|/M) so the
    expected kept mass matches the memory budget M.
    """
    if not edges:
        return 0.0
    if N is None:
        N = max(1, int(math.ceil(len(edges) / float(max(1, M)))))
    vertices = {u for u, v in edges} | {v for u, v in edges}
    color = {u: rng.randrange(N) for u in vertices}
    sample = [(u, v) for u, v in edges if color[u] == color[v]]
    if not sample:
        return 0.0
    adj = degrees_and_adj_from_sample(sample)
    count = _count_triangles_in_adj(sample, adj)
    return count * (N ** 2)


def buriol_pods06(edges, M, rng):
    """Buriol, Frahling, Leonardi, Marchetti-Spaccamela, Sohler,
    'Counting triangles in data streams' (PODS 2006).

    Classic triad-sampling estimator. For each of M independent samples:
    pick a stream position t uniformly, let (u,v) = edges[t], pick a
    random vertex w != u,v from V, and set beta = 1 iff both (u,w) and
    (v,w) appear at positions > t in the stream. Each triangle is
    captured by exactly one such ordering (when its first-to-arrive edge
    is the sampled edge), so E[beta] = T / (m * (n - 2)). The estimator
    is m * (n - 2) * sum(beta) / M.

    We implement an offline two-pass form: pre-index edge positions for
    a binary-search check of "appears after t", matching the other
    baselines which already have the full edge list in memory. This
    departs from the streaming single-pass description in the original
    paper but is functionally equivalent for accuracy evaluation.
    """
    m = len(edges)
    if m < 3:
        return 0.0
    vertex_set = set()
    for u, v in edges:
        vertex_set.add(u); vertex_set.add(v)
    vertices = list(vertex_set)
    n = len(vertices)
    if n < 3:
        return 0.0
    edge_positions = defaultdict(list)
    for i, (u, v) in enumerate(edges):
        key = (u, v) if u < v else (v, u)
        edge_positions[key].append(i)
    success = 0
    for _ in range(M):
        t = rng.randrange(m)
        u, v = edges[t]
        while True:
            w = vertices[rng.randrange(n)]
            if w != u and w != v:
                break
        k_uw = (u, w) if u < w else (w, u)
        k_vw = (v, w) if v < w else (w, v)
        pos_uw = edge_positions.get(k_uw)
        pos_vw = edge_positions.get(k_vw)
        if not pos_uw or not pos_vw:
            continue
        i1 = bisect.bisect_right(pos_uw, t)
        i2 = bisect.bisect_right(pos_vw, t)
        if i1 < len(pos_uw) and i2 < len(pos_vw):
            success += 1
    return m * (n - 2) * success / float(M)


def thinkd_acc(edges, M, rng):
    """ThinkD-acc insertion-only specialization.

    Maintains reservoir of size M; counts on arrival with weight
    xi_t = max(1, t(t-1)/(M(M-1))) * (t-1)/(M*?) ...
    We use the per-edge weight n_t = t*(t-1)(t-2)/(M*(M-1)*(M-2)) when t>M,
    applied per-triangle as in ThinkD-acc (equiv. to TRIEST-impr with a
    tighter unbiased weight). Here we use the author-provided accurate
    estimator: add 1 * weight_acc to tau for each triangle observed on
    arrival, where weight_acc = max(1, (t-1)/(M))*(t-2)/(M-1)).
    """
    sample = []
    adj = defaultdict(set)
    tau = 0.0
    t = 0
    for u, v in edges:
        t += 1
        if t > 2 and M > 1:
            weight = max(1.0, ((t - 1) / float(M)) * ((t - 2) / float(M - 1)))
        else:
            weight = 1.0
        common = adj[u] & adj[v]
        tau += weight * len(common)
        if t <= M:
            sample.append((u, v))
            adj[u].add(v); adj[v].add(u)
        else:
            if rng.random() < M / t:
                idx = rng.randrange(M)
                eu, ev = sample[idx]
                adj[eu].discard(ev); adj[ev].discard(eu)
                sample[idx] = (u, v)
                adj[u].add(v); adj[v].add(u)
    return tau


def neighborhood_sampling(edges, M, rng):
    """Pavan et al. 2013 neighborhood sampling with r = M parallel estimators.

    Each estimator samples: (1) a uniformly random edge e1 (by pass 1
    reservoir of size 1), (2) a random edge e2 adjacent to e1 arriving
    later and sharing a vertex, (3) checks if the closing edge exists
    later. The per-estimator estimator Y = m * c * 1[triangle closed]
    where c counts wedges. We average over M estimators and scale.
    """
    m_total = len(edges)
    if m_total == 0:
        return 0.0
    r = max(1, M)

    # Estimator state arrays
    e1 = [None] * r
    e1_count = [0] * r
    e2 = [None] * r
    wedge_count = [0] * r
    closed = [False] * r

    for t, (u, v) in enumerate(edges, start=1):
        for i in range(r):
            # Stage 1: reservoir of size 1 over all edges
            e1_count[i] = t
            if e1[i] is None or rng.random() < 1.0 / t:
                e1[i] = (u, v)
                e2[i] = None
                wedge_count[i] = 0
                closed[i] = False
                continue

            a, b = e1[i]
            shares = (u == a) or (u == b) or (v == a) or (v == b)
            # Skip duplicate edges
            if shares and not ((u == a and v == b) or (u == b and v == a)):
                wedge_count[i] += 1
                if e2[i] is None or rng.random() < 1.0 / wedge_count[i]:
                    e2[i] = (u, v)
                continue

            # Stage 3: closing edge check
            if e2[i] is not None:
                a2, b2 = e1[i]
                c2, d2 = e2[i]
                # Third side endpoints
                shared = set([a2, b2]) & set([c2, d2])
                if shared:
                    s = shared.pop()
                    p = (a2 if a2 != s else b2)
                    q = (c2 if c2 != s else d2)
                    cur = {u, v}
                    if cur == {p, q}:
                        closed[i] = True

    estimates = []
    for i in range(r):
        if e1[i] is None:
            continue
        Y = m_total * wedge_count[i] * (1.0 if closed[i] else 0.0)
        estimates.append(Y)
    if not estimates:
        return 0.0
    return float(np.mean(estimates))


def jha_birthday(edges, M, rng):
    """Jha-Seshadhri-Pinar (KDD'13): birthday-paradox wedge reservoir.

    Maintain reservoir of M wedges sampled uniformly from the wedge
    stream induced by a reservoir of edges. Estimate transitivity k and
    then T = k * W_total / 3. We use a simplified single-pass version:
    - edge reservoir R_e (size M/2) via standard reservoir
    - wedge reservoir R_w (size M/2) via reservoir over induced wedges
    - closed count = fraction of wedges in R_w whose closing edge appears
      later in the stream
    - T = closed_frac * W_total_est / 3
    """
    half = max(1, M // 2)
    R_e = []
    R_w = []   # list of wedges (a, b, c) meaning edges (a,b),(b,c)
    w_seen = 0
    closed = 0
    t = 0

    adj = defaultdict(set)

    def insert_reservoir(res, item, seen, cap, rng):
        if len(res) < cap:
            res.append(item)
        else:
            idx = rng.randrange(seen)
            if idx < cap:
                res[idx] = item

    for u, v in edges:
        t += 1
        # First: check if this edge closes any wedge in R_w
        for j, (a, b, c) in enumerate(R_w):
            if {u, v} == {a, c}:
                closed += 1
                # Mark this wedge as closed by moving it out (don't double-count)
                R_w[j] = None
        R_w[:] = [w for w in R_w if w is not None]

        # Form new wedges from u-* and v-*
        new_wedges = []
        for nbr in adj[u]:
            if nbr != v:
                new_wedges.append((nbr, u, v))
        for nbr in adj[v]:
            if nbr != u:
                new_wedges.append((nbr, v, u))

        for w in new_wedges:
            w_seen += 1
            insert_reservoir(R_w, w, w_seen, half, rng)

        # Edge reservoir (over all edges)
        insert_reservoir(R_e, (u, v), t, half, rng)
        adj[u].add(v); adj[v].add(u)

    if w_seen == 0:
        return 0.0
    kappa = closed / max(1, len(R_w) + closed)
    return kappa * w_seen / 3.0


def _great_run(edges, k, variant, rng, alpha=0.1, z=0.25,
               alpha_floor=0.1, alpha_ceil=0.5):
    """Shared implementation of GREAT-I, GREAT-II, and GREAT+.

    Wu et al., "GREAT: Generalized Reservoir Sampling based Triangle
    Counting Estimation over Streaming Graphs", PVLDB 18(7):2031-2043,
    2025 (Algorithms 1-3, Section 3; GREAT+ in Section 4).

    variant ∈ {"I", "II", "+"}.
      - "I"  : p_uv^(s) = (1-alpha)^r   (uniform sample of stream)
      - "II" : p_uv^(s) = min(1, k/t)   (approx. uniform)
      - "+"  : same insert prob as II, but alpha is re-derived each
               round as 1 - z ** (1 / y_avg), where y_avg is the
               average computational-round interval of triangles
               discovered in the previous round (Eqs. 10-11).
    """
    sample = {}          # (a,b) sorted -> (p_s, r_entered)
    adj = defaultdict(dict)
    size = 0
    t = 0
    r = 0
    tau = 0.0
    cum_surv = [1.0]     # cum_surv[i] = prod_{j=1..i} (1 - alpha_j)
    y_sum = 0.0
    y_cnt = 0
    alpha_cur = alpha

    def ek(a, b):
        return (a, b) if a <= b else (b, a)

    for u, v in edges:
        t += 1

        # --- Algorithm 2: TriangleCountingEst on arrival ---
        if u in adj and v in adj:
            na, nb = adj[u], adj[v]
            common = na.keys() & nb.keys() if len(na) <= len(nb) else nb.keys() & na.keys()
            for w in common:
                p_s_uw, r_uw = sample[ek(u, w)]
                p_s_vw, r_vw = sample[ek(v, w)]
                surv_uw = cum_surv[r] / cum_surv[r_uw]
                surv_vw = cum_surv[r] / cum_surv[r_vw]
                P = (p_s_uw * surv_uw) * (p_s_vw * surv_vw)
                if P > 0:
                    tau += 1.0 / P
                    y_sum += (2 * r - r_uw - r_vw)
                    y_cnt += 1

        # --- Algorithm 1: GRS ---
        if t <= k:
            key = ek(u, v)
            if key not in sample:
                sample[key] = (1.0, 0)
                adj[u][v] = None
                adj[v][u] = None
                size += 1
        else:
            if size >= k:
                if variant == "+":
                    if y_cnt > 0:
                        y_avg = y_sum / y_cnt
                        if y_avg > 1e-9:
                            a_new = 1.0 - z ** (1.0 / y_avg)
                            alpha_cur = max(alpha_floor, min(alpha_ceil, a_new))
                    y_sum = 0.0
                    y_cnt = 0

                # Independent-Bernoulli removal at rate alpha_cur
                to_remove = [e for e in sample if rng.random() < alpha_cur]
                for e in to_remove:
                    a, b = e
                    del adj[a][b]
                    del adj[b][a]
                    del sample[e]
                size -= len(to_remove)
                r += 1
                cum_surv.append(cum_surv[-1] * (1.0 - alpha_cur))

            if variant == "I":
                p_uv_s = (1.0 - alpha) ** r
            else:  # II and +
                p_uv_s = min(1.0, k / float(t))

            if rng.random() < p_uv_s and p_uv_s > 0:
                key = ek(u, v)
                if key not in sample:
                    sample[key] = (p_uv_s, r)
                    adj[u][v] = None
                    adj[v][u] = None
                    size += 1

    return tau


def great_i(edges, M, rng):
    return _great_run(edges, M, "I", rng, alpha=0.1)


def great_ii(edges, M, rng):
    return _great_run(edges, M, "II", rng, alpha=0.1)


def great_plus(edges, M, rng):
    return _great_run(edges, M, "+", rng, alpha=0.1, z=0.25,
                      alpha_floor=0.1, alpha_ceil=0.5)


def wrs(edges, M, rng, gamma=0.2):
    """Waiting Room Sampling.

    Shin, Hammoud, Lee, Oh, Faloutsos, "WRS: Waiting Room Sampling for
    Accurate Triangle Counting in Real Graph Streams" (ICDM'17 /
    TKDD'20). Splits memory budget M into a FIFO waiting-room of size
    m_w = round(gamma*M) holding most recent edges and a reservoir of
    size m_r = M - m_w for older edges, reservoir-sampled as they exit
    the waiting room. Triangles counted on arrival with weight
    kappa^(# incident edges residing in reservoir), where
    kappa = max(1, (t-m_w)/m_r).
    """
    m_w = max(1, int(round(gamma * M)))
    m_r = max(1, M - m_w)

    WR = deque()
    R_slots = []
    adj_wr = defaultdict(set)
    adj_r = defaultdict(set)
    t_R = 0
    tau = 0.0

    for u, v in edges:
        # Count triangles: for each common neighbor across WR∪R
        nu_wr, nv_wr = adj_wr[u], adj_wr[v]
        nu_r, nv_r = adj_r[u], adj_r[v]
        common = (nu_wr | nu_r) & (nv_wr | nv_r)
        if common:
            t_now = len(WR) + t_R  # edges seen so far
            denom = max(1, t_now - m_w)
            kappa = max(1.0, denom / float(m_r))
            for w in common:
                in_r = (w in nu_r) + (w in nv_r)
                tau += kappa ** in_r

        WR.append((u, v))
        adj_wr[u].add(v); adj_wr[v].add(u)

        if len(WR) > m_w:
            ou, ov = WR.popleft()
            adj_wr[ou].discard(ov); adj_wr[ov].discard(ou)
            t_R += 1
            if len(R_slots) < m_r:
                R_slots.append((ou, ov))
                adj_r[ou].add(ov); adj_r[ov].add(ou)
            elif rng.random() < m_r / float(t_R):
                idx = rng.randrange(m_r)
                ru, rv = R_slots[idx]
                adj_r[ru].discard(rv); adj_r[rv].discard(ru)
                R_slots[idx] = (ou, ov)
                adj_r[ou].add(ov); adj_r[ov].add(ou)
    return tau


def furl(edges, M, rng):
    """FURL: deterministic hash-based edge sampling (biased).

    Han, Oh, Kang (as described in GREAT's related-work table). Sample
    edge e iff h(e) < p, where p = M/|E| and h is a hash uniform in
    [0,1]. Biased due to hash collisions / non-uniformity of h. The
    rng reseeds the hash per-trial so independent trials vary.
    """
    if not edges:
        return 0.0
    p = M / float(len(edges))
    if p <= 0:
        return 0.0
    salt = rng.randrange(1 << 30)
    sample = []
    for u, v in edges:
        a, b = (u, v) if u <= v else (v, u)
        h = hashlib.blake2b(
            f"{salt}|{a}|{b}".encode(), digest_size=8).digest()
        val = int.from_bytes(h, "big") / float(1 << 64)
        if val < p:
            sample.append((u, v))
    if not sample:
        return 0.0
    adj = degrees_and_adj_from_sample(sample)
    count = _count_triangles_in_adj(sample, adj)
    return count / (p ** 3)


def thinkd_fast(edges, M, rng):
    """ThinkD-fast insertion-only specialization.

    Shin et al., "Think Before You Discard" (ECML-PKDD'18). The "fast"
    variant counts on arrival using the current reservoir estimate of
    sampling rate without maintaining the full global triangle
    counter. For insertion-only streams this reduces to reservoir
    sampling + on-arrival counting with weight (t/M)^2 when t > M.
    """
    sample = []
    adj = defaultdict(set)
    tau = 0.0
    t = 0
    for u, v in edges:
        t += 1
        if t > 2 and M > 0:
            weight = max(1.0, (t / float(M)) ** 2)
        else:
            weight = 1.0
        tau += weight * len(adj[u] & adj[v])
        if t <= M:
            sample.append((u, v))
            adj[u].add(v); adj[v].add(u)
        else:
            if rng.random() < M / float(t):
                idx = rng.randrange(M)
                eu, ev = sample[idx]
                adj[eu].discard(ev); adj[ev].discard(eu)
                sample[idx] = (u, v)
                adj[u].add(v); adj[v].add(u)
    return tau


# Martingale (Stefani et al., PVLDB'17, follow-up to TRIEST) reduces to
# TriestImpr on insertion-only streams: same running weighted counter,
# same weighting function (t-1)(t-2)/(M(M-1)). Exposed as an alias.
martingale = triest_impr


def tonic(edges, M, rng, alpha=0.05, beta=0.2):
    """Tonic: triangle counting with predictions (Boldrin & Vandin, ICDM'24).

    Combines waiting-room sampling, a heavy-edge buffer ranked by a
    predictor, and reservoir sampling over "light" edges. Uses the
    paper's MinDegreePredictor: OH({u,v}) = min(deg(u), deg(v)), with
    degrees computed by a pre-pass over the stream.

    Memory budget M is split into:
        |W|  = round(M * alpha)                   (FIFO waiting room)
        |H|  = round(M * (1-alpha) * beta)        (heavy edges by OH)
        |SL| = M - |W| - |H|                      (light reservoir)

    Defaults alpha=0.05, beta=0.2 per Section 5.2 ("leads to good
    results across all datasets, fixed in all subsequent experiments").
    Returns unbiased estimate of global triangle count.
    """
    kW = max(1, int(round(M * alpha)))
    kH = max(0, int(round(M * (1.0 - alpha) * beta)))
    kSL = max(1, M - kW - kH)

    deg = defaultdict(int)
    for u, v in edges:
        deg[u] += 1
        deg[v] += 1

    def OH(u, v):
        return min(deg[u], deg[v])

    W = deque()
    W_set = set()
    H = {}
    SL = set()
    adj = defaultdict(set)
    loc = {}
    ell = 0
    tau = 0.0

    import heapq
    H_heap = []

    def _key(a, b):
        return (a, b) if a <= b else (b, a)

    def _push_H(e):
        H[e] = True
        heapq.heappush(H_heap, (OH(*e), rng.random(), e))

    def _pop_lightest_in_H():
        while H_heap:
            val, _, e = H_heap[0]
            if e in H and OH(*e) == val:
                heapq.heappop(H_heap)
                del H[e]
                return e
            heapq.heappop(H_heap)
        return None

    def _peek_lightest_val():
        while H_heap:
            val, _, e = H_heap[0]
            if e in H and OH(*e) == val:
                return val, e
            heapq.heappop(H_heap)
        return None, None

    def _add_edge(u, v, where):
        k = _key(u, v)
        adj[u].add(v); adj[v].add(u)
        loc[k] = where
        return k

    def _remove_edge(u, v):
        k = _key(u, v)
        adj[u].discard(v); adj[v].discard(u)
        loc.pop(k, None)
        return k

    for u, v in edges:
        common = adj[u] & adj[v]
        if common:
            denom1 = kSL * (kSL - 1)
            denom2 = (ell - 1) if ell > 1 else 1
            for w in common:
                uw_sl = loc.get(_key(u, w)) == "SL"
                vw_sl = loc.get(_key(v, w)) == "SL"
                if uw_sl and vw_sl:
                    if ell <= 1:
                        p = 1.0
                    else:
                        p = min(1.0, (kSL / float(ell)) *
                                ((kSL - 1) / float(ell - 1)))
                elif uw_sl or vw_sl:
                    p = 1.0 if ell == 0 else min(1.0, kSL / float(ell))
                else:
                    p = 1.0
                if p > 0:
                    tau += 1.0 / p

        if len(W) < kW:
            W.append((u, v))
            W_set.add(_key(u, v))
            _add_edge(u, v, "W")
            continue

        x, y = W.popleft()
        xk = _key(x, y)
        W_set.discard(xk)
        loc[xk] = None
        W.append((u, v))
        W_set.add(_key(u, v))
        _add_edge(u, v, "W")

        if len(H) < kH:
            if kH > 0:
                _push_H(xk)
                loc[xk] = "H"
            else:
                ell += 1
                if len(SL) < kSL:
                    SL.add(xk)
                    loc[xk] = "SL"
                else:
                    p_samp = kSL / float(ell)
                    if rng.random() < p_samp:
                        evict = rng.choice(list(SL))
                        SL.discard(evict)
                        a, b = evict
                        adj[a].discard(b); adj[b].discard(a)
                        loc.pop(evict, None)
                        SL.add(xk)
                        loc[xk] = "SL"
                    else:
                        a, b = xk
                        adj[a].discard(b); adj[b].discard(a)
                        loc.pop(xk, None)
            continue

        ell += 1
        light_val, light_e = _peek_lightest_val()
        new_val = OH(*xk)
        if light_e is not None and new_val > light_val:
            _pop_lightest_in_H()
            _push_H(xk)
            loc[xk] = "H"
            candidate = light_e
        else:
            candidate = xk

        if len(SL) < kSL:
            SL.add(candidate)
            loc[candidate] = "SL"
        else:
            p_samp = kSL / float(ell)
            if rng.random() < p_samp:
                evict = rng.choice(list(SL))
                SL.discard(evict)
                a, b = evict
                adj[a].discard(b); adj[b].discard(a)
                loc.pop(evict, None)
                SL.add(candidate)
                loc[candidate] = "SL"
            else:
                a, b = candidate
                adj[a].discard(b); adj[b].discard(a)
                loc.pop(candidate, None)

    return tau


BASELINES = {
    "NaiveScale": naive_scale,
    "TriestBase": triest_base,
    "TriestImpr": triest_impr,
    "Martingale": martingale,
    "MascotC": mascot_c,
    "MascotI": mascot_i,
    "ColorfulTC": colorful_tc,
    "BuriolPODS": buriol_pods06,
    "ThinkDAcc": thinkd_acc,
    "ThinkDFast": thinkd_fast,
    "NeighborhoodSampling": neighborhood_sampling,
    "JhaBirthday": jha_birthday,
    "WRS": wrs,
    "FURL": furl,
    "GreatI": great_i,
    "GreatII": great_ii,
    "GreatPlus": great_plus,
    "Tonic": tonic,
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
                   default="0.01,0.02,0.03,0.05,0.07,0.09,0.1,0.15,0.2",
                   help="comma-separated list of space fractions")
    p.add_argument("--baselines", type=str,
                   default=",".join(BASELINES.keys()))
    p.add_argument("--counts", type=str, default=None,
                   help="optional JSON {filename: true_triangle_count}")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()

    space_fracs = [float(x) for x in args.space.split(",")]
    selected = [b.strip() for b in args.baselines.split(",") if b.strip()]
    for b in selected:
        if b not in BASELINES:
            print(f"unknown baseline: {b} (choose from {list(BASELINES)})",
                  file=sys.stderr)
            sys.exit(2)

    truth_map = {}
    if args.counts and os.path.exists(args.counts):
        with open(args.counts) as fh:
            truth_map = json.load(fh)

    os.makedirs(os.path.dirname(args.out_csv) or ".", exist_ok=True)
    with open(args.out_csv, "w") as fh:
        fh.write("file, baseline, space_frac, mean_err, std_err, max_err, min_err, "
                 "mean_time_s, std_time_s, |E|, T, errors..., times...\n")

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
                print(f"computing ground truth for {fname} ({len(edges)} edges) ...")
                T = ground_truth_triangles(edges)
            print(f"{fname}: |E|={len(edges)}, T={T}")
            if T <= 0:
                print(f"skip {fname}: T={T}")
                continue

            for frac in space_fracs:
                M = max(1, math.ceil(frac * len(edges)))
                for name in selected:
                    algo = BASELINES[name]
                    errs = []
                    times = []
                    for trial in range(args.trials):
                        rng = random.Random(args.seed * 1000003
                                            + hash((name, frac, trial)) % 10_000_019)
                        shuffled = edges[:]
                        rng.shuffle(shuffled)
                        t0 = time.perf_counter()
                        est = algo(shuffled, M, rng)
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
                          f"err={err_arr.mean():.4f}±{err_arr.std(ddof=1) if err_arr.size>1 else 0:.4f} "
                          f"time={time_arr.mean()*1000:.1f}ms")

    print(f"wrote {args.out_csv}")


if __name__ == "__main__":
    main()

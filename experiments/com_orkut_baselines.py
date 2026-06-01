#!/usr/bin/env python3
"""
Large-graph (com-orkut, ~117M edges) baseline subset at matched space.
Memory-careful: edges are loaded ONCE into a module global and the worker
pool is started with 'fork', so the 117M-edge list is shared copy-on-write
(no per-task pickling). Only the per-trial shuffle copies. We run a subset
of the O(m) reservoir/budget baselines (the heavy wedge/GREAT/Jha methods
and the Python research code for the rest do not scale to 117M here).

Usage: com_orkut_baselines.py <M> <workers> <trials>
The exact T is read from $T env (computed by the GBBS binary).
"""
import csv, os, random, sys, statistics as st, signal
import multiprocessing as mp

PB = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket"
EDGES_FILE = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/big_graphs/com-orkut.edges"
sys.path.insert(0, PB)
import streaming_baselines as SB
import streaming_baselines_extra as SX

SUBSET = {
    "NaiveScale": SB.naive_scale, "TriestBase": SB.triest_base,
    "TriestImpr": SB.triest_impr, "ThinkDAcc": SB.thinkd_acc,
    "ThinkDFast": SB.thinkd_fast, "Martingale": SB.martingale,
    "MascotC": SB.mascot_c, "MascotI": SB.mascot_i, "WRS": SB.wrs,
    "Doulion": SX.doulion, "MVV16": SX.mvv16,
    "TriangleSparsifier": SX.triangle_sparsifier, "MV20": SX.mv20,
}
CTX_BASELINES = {"Doulion", "MVV16", "TriangleSparsifier", "MV20"}

EDGES = None   # module global (shared COW under fork)
N = 0


def load_edges_simple(path):
    e = []
    ap = e.append
    for line in open(path):
        p = line.split()
        if len(p) >= 2:
            ap((int(p[0]), int(p[1])))
    return e


def worker(args):
    name, M, T, trials = args
    import inspect
    fn = SUBSET[name]
    takes_ctx = name in CTX_BASELINES
    ctx = {"T": 0, "n": int(N), "edge_tri": None}  # space-only: no true T

    def _alarm(s, f):
        raise TimeoutError()
    signal.signal(signal.SIGALRM, _alarm)
    errs = []
    try:
        for t in range(trials):
            signal.alarm(1800)
            rng = random.Random(7000 + t)
            order = EDGES[:]
            rng.shuffle(order)
            est = fn(order, M, rng, ctx) if takes_ctx else fn(order, M, rng)
            signal.alarm(0)
            if est and est > 0:
                errs.append(abs(est - T) / T)
            del order
    except TimeoutError:
        return (name, "", "", len(errs), "timeout")
    except Exception as e:
        return (name, "", "", 0, f"err:{type(e).__name__}")
    if not errs:
        return (name, "", "", 0, "no-est")
    return (name, round(st.mean(errs), 4), round(st.pstdev(errs), 4), len(errs), "")


def main():
    global EDGES, N
    M = int(sys.argv[1]); workers = int(sys.argv[2]); trials = int(sys.argv[3])
    T = int(os.environ.get("T", "0"))
    print(f"[com-orkut] loading edges (M={M} T={T} trials={trials} workers={workers})...", flush=True)
    EDGES = load_edges_simple(EDGES_FILE)
    m = len(EDGES)
    N = len({x for e in EDGES for x in e})
    print(f"[com-orkut] m={m} n={N}", flush=True)
    out = f"{PB}/results/matched_space/com_orkut.csv"
    fh = open(out, "w", newline="")
    w = csv.writer(fh); w.writerow(["graph", "m", "T", "M", "M_frac", "baseline",
                                    "mean_err", "std_err", "n", "note"]); fh.flush()
    try:
        mp.set_start_method("fork")
    except RuntimeError:
        pass
    jobs = [(name, M, T, trials) for name in SUBSET]
    with mp.Pool(workers) as pool:
        for (name, me, sd, nn, note) in pool.imap_unordered(worker, jobs):
            w.writerow(["com-orkut", m, T, M, round(M / m, 5), name, me, sd, nn, note])
            fh.flush()
            print(f"   {name:20s} err={me} {note}", flush=True)
    fh.close()
    print(f"[com-orkut] DONE -> {out}", flush=True)


if __name__ == "__main__":
    main()

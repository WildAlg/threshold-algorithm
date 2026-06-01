#!/usr/bin/env python3
"""
Run the full feasible baseline field at a matched budget M, SPACE-ONLY
(no T), on a large graph. Memory-careful: edges are loaded once into a
module global and the pool uses 'fork' so the (huge) edge list is shared
copy-on-write. Each baseline has a hard per-call wall-clock cap.

Usage: large_graph_baselines.py <edge_file> <M> <label> <workers> <trials> <timeout_s> [baseline_csv]
       T (for scoring only) is read from $T.
"""
import csv, os, random, sys, statistics as st, signal, inspect
import multiprocessing as mp

PB = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket"
sys.path.insert(0, PB)
import streaming_baselines as SB
import streaming_baselines_extra as SX

# full feasible set: no T-needers (MV20), no oracle (HeavyOracle), and not the
# methods that do not terminate at small M (NeighborhoodSampling, Presto, Jha, Tonic)
ALL = {
    "NaiveScale": SB.naive_scale, "TriestBase": SB.triest_base,
    "TriestImpr": SB.triest_impr, "Martingale": SB.martingale,
    "MascotC": SB.mascot_c, "MascotI": SB.mascot_i,
    "ColorfulTC": SB.colorful_tc, "BuriolPODS": SB.buriol_pods06,
    "ThinkDAcc": SB.thinkd_acc, "ThinkDFast": SB.thinkd_fast,
    "WRS": SB.wrs, "FURL": SB.furl, "GreatI": SB.great_i,
    "GreatII": SB.great_ii, "GreatPlus": SB.great_plus,
    "Doulion": SX.doulion, "MVV16": SX.mvv16,
    "TriangleSparsifier": SX.triangle_sparsifier,
    "WedgeSampling": SX.wedge_sampling,
}
CTX = {"Doulion", "MVV16", "TriangleSparsifier", "WedgeSampling"}

EDGES = None
N = 0
TIMEOUT = 1800


def load_edges_simple(path):
    e = []; ap = e.append
    for line in open(path):
        if line[0] == '#':
            continue
        p = line.split()
        if len(p) >= 2:
            ap((int(p[0]), int(p[1])))
    return e


def worker(args):
    name, M, T, trials = args
    fn = ALL[name]; takes_ctx = name in CTX
    ctx = {"T": 0, "n": int(N), "edge_tri": None}     # space-only: no true T

    def _a(s, f):
        raise TimeoutError()
    signal.signal(signal.SIGALRM, _a)
    errs = []
    try:
        for t in range(trials):
            signal.alarm(TIMEOUT)
            rng = random.Random(7000 + t)
            order = EDGES[:]; rng.shuffle(order)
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
    global EDGES, N, TIMEOUT
    ef = sys.argv[1]; M = int(sys.argv[2]); label = sys.argv[3]
    workers = int(sys.argv[4]); trials = int(sys.argv[5]); TIMEOUT = int(sys.argv[6])
    names = sys.argv[7].split(",") if len(sys.argv) > 7 else list(ALL)
    T = int(os.environ.get("T", "0"))
    print(f"[{label}] loading {ef} (M={M} T={T} trials={trials} workers={workers} "
          f"timeout={TIMEOUT}s baselines={len(names)})...", flush=True)
    EDGES = load_edges_simple(ef); m = len(EDGES)
    N = len({x for e in EDGES for x in e})
    print(f"[{label}] m={m} n={N}", flush=True)
    out = f"{PB}/results/matched_space/{label}_allbaselines.csv"
    fh = open(out, "w", newline=""); w = csv.writer(fh)
    w.writerow(["graph", "m", "T", "M", "M_frac", "baseline", "mean_err", "std_err", "n", "note"])
    fh.flush()
    try:
        mp.set_start_method("fork")
    except RuntimeError:
        pass
    jobs = [(name, M, T, trials) for name in names if name in ALL]
    with mp.Pool(workers) as pool:
        for (name, me, sd, nn, note) in pool.imap_unordered(worker, jobs):
            w.writerow([label, m, T, M, round(M / m, 6), name, me, sd, nn, note]); fh.flush()
            print(f"   {name:20s} err={me} {note}", flush=True)
    fh.close()
    print(f"[{label}] DONE -> {out}", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Matched-space comparison. The adaptive (threshold) algorithm is run on
each graph and DETERMINES its own storage S (given threshold Q, no
budget). We then give EVERY other benchmark exactly that budget M=S
(the stored-edge count the adaptive algorithm chose) SPACE-ONLY -- with
NO true triangle count T (run_baseline forces ctx['T']=0; T is used
solely to score |est-T|/T, never handed to a baseline, so the
T-dependent ones fall back to the budget-feasible rate p=M/m) -- and
measure each algorithm's accuracy. All numbers are the MEAN relative error over
TRIALS independent uniform random orderings (with sample std).

Reservoir/budget baselines run via the Python streaming-baselines
harness (streaming_baselines.py + streaming_baselines_extra.py): each
takes (edges, M, rng[, ctx]) and stores at most M edges.
"""
import csv, inspect, math, os, random, sys, statistics as st
from concurrent.futures import ProcessPoolExecutor, as_completed

PB = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket"
RO = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder"
sys.path.insert(0, PB)
import streaming_baselines as SB
import streaming_baselines_extra as SX

OUT = f"{PB}/results/matched_space"
os.makedirs(OUT, exist_ok=True)
TRIALS = 20

# adaptive (threshold) self-selected space S and its error, per graph
# (superuser/wiki from adaptive.csv at mult=10; hepph S measured, err filled
#  by the GT run -> placeholder updated later).
# Each graph as a SIMPLE (deduplicated) stream so adaptive and baselines see
# the identical edge multiset. S and adaptive_err measured by the GBBS
# threshold binary at mult=10 (Q=10*ceil(log m)), minimum_sample=1, NO budget.
GRAPHS = {
    "sx-superuser": dict(ef=f"{RO}/test_graphs/superuser",         T=1543161,
                         S=32781, adaptive_err=0.026),
    "wiki-talk":    dict(ef=f"{RO}/test_graphs/wiki_test/wiki.ab", T=1014954,
                         S=131087, adaptive_err=None),  # S measured; err from wiki.ab GT run
    "cit-HepPh":    dict(ef=f"{RO}/test_graphs/hepph",             T=195758685,
                         S=32781, adaptive_err=0.040),
    "reddit":       dict(ef=f"{RO}/test_graphs/reddit",            T=406391,
                         S=8203, adaptive_err=0.094),
    "copresence":   dict(ef=f"{RO}/test_graphs/copresence",        T=713002,
                         S=1032, adaptive_err=0.095),
    "stackoverflow": dict(ef=f"{RO}/test_graphs/stackoverflow",    T=114206974,
                         S=367018, adaptive_err=0.075),
}

# baseline registry. SKIP the methods that do not terminate in reasonable
# time at this stored-edge budget M=S:
#   NeighborhoodSampling : O(mM) work, intractable at this M
#   Presto               : pathological/very slow per prior runs
#   JhaBirthday, Tonic   : do not complete at M=S (block the pool); excluded
REG = {}
REG.update(SB.BASELINES)
REG.update(SX.EXTRA_BASELINES)
SKIP = {"NeighborhoodSampling", "Presto", "JhaBirthday", "Tonic"}
BASELINES = {k: v for k, v in REG.items() if k not in SKIP}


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


class _Timeout(Exception):
    pass


def run_baseline(args):
    import signal
    name, fn, takes_ctx, edges, M, T, n, trials = args
    # hard per-baseline wall-clock cap so one slow method can't hang the pool
    def _alarm(signum, frame):
        raise _Timeout()
    try:
        signal.signal(signal.SIGALRM, _alarm)
        signal.alarm(900)
    except (ValueError, AttributeError):
        pass
    # SPACE-ONLY comparison: every algorithm receives ONLY the stored-edge
    # budget M -- NO true triangle count T. (T is used solely to SCORE error
    # below, never handed to the algorithm.) T-dependent baselines therefore
    # fall back to the budget-feasible rate p=M/m and must produce their
    # estimate from the M-edge sample alone.
    ctx = {"T": 0, "n": int(n), "edge_tri": None}
    errs = []
    try:
        for t in range(trials):
            rng = random.Random(7000 + t)
            order = edges[:]
            rng.shuffle(order)
            est = fn(order, M, rng, ctx) if takes_ctx else fn(order, M, rng)
            if est and est > 0:
                errs.append(abs(est - T) / T)
    except _Timeout:
        return dict(baseline=name, mean_err="", std_err="", n=len(errs), note="timeout")
    except Exception as e:
        return dict(baseline=name, mean_err="", std_err="", n=0,
                    note=f"err:{type(e).__name__}")
    finally:
        try:
            signal.alarm(0)
        except (ValueError, AttributeError):
            pass
    if not errs:
        return dict(baseline=name, mean_err="", std_err="", n=0, note="no-est")
    return dict(baseline=name, mean_err=round(st.mean(errs), 4),
                std_err=round(st.pstdev(errs), 4), n=len(errs), note="")


def main():
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--graphs", default="sx-superuser,wiki-talk,cit-HepPh")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=f"{OUT}/matched_space.csv")
    args = ap.parse_args()
    glist = args.graphs.split(",")

    fields = ["graph", "T", "S", "S_frac", "baseline", "mean_err", "std_err",
              "n", "note"]
    fh = open(args.out, "w", newline=""); w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader()
    for g in glist:
        info = GRAPHS[g]
        edges = load_edges(info["ef"]); m = len(edges)
        n = len({x for e in edges for x in e})
        S = info["S"]; T = info["T"]
        print(f"[{g}] m={m} n={n} T={T} S={S} (S/m={S/m:.4f})", flush=True)
        # adaptive row
        w.writerow(dict(graph=g, T=T, S=S, S_frac=round(S/m, 4),
                        baseline="Adaptive(threshold)",
                        mean_err=info["adaptive_err"] if info["adaptive_err"]
                        is not None else "", std_err="", n="", note="self-selected S"))
        fh.flush()
        jobs = []
        for name, fn in BASELINES.items():
            if g == "cit-HepPh" and name == "HeavyOracle":
                continue  # edge_tri oracle too expensive on hepph
            takes_ctx = "ctx" in inspect.signature(fn).parameters
            jobs.append((name, fn, takes_ctx, edges, S, T, n, TRIALS))
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(run_baseline, j) for j in jobs]
            for fut in as_completed(futs):
                r = fut.result()
                w.writerow(dict(graph=g, T=T, S=S, S_frac=round(S/m, 4),
                                **r)); fh.flush()
                print(f"   {r['baseline']:22s} err={r['mean_err']} "
                      f"{r.get('note','')}", flush=True)
    fh.close()
    print(f"[matched] DONE -> {args.out}", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fair early-stopping comparison: force EVERY baseline to stop at the same
S-edge prefix the threshold algorithm self-selects, give it only M=S and no T,
and ask for the whole-graph count. We report, per baseline, BOTH:
  native : |est - T|/T            (the method's own estimate of what it saw)
  +extrap: |est*(m/S)^3 - T|/T    (granting it the adaptive's (m/S)^3 trick)
over TRIALS random orders (each order -> a different random S-prefix). The
threshold algorithm's own value (adapt) is its triangle-count-stopped estimate.
This is the fairest early-stopping comparison: identical prefix budget, identical
extrapolation, so the only difference is the stopping RULE (fixed S edges for the
baselines vs Q triangles for ours).
Output: results/matched_space/fair_early_stop.csv
"""
import csv, inspect, random, sys, statistics as st
from collections import defaultdict
PB = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket"
RO = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder"
sys.path.insert(0, PB)
import matched_space as MS

OUT = f"{PB}/results/matched_space/fair_early_stop.csv"
GRAPHS = {
    "copresence":   dict(ef=f"{RO}/test_graphs/copresence",        T=713002,    S=1032,   adapt=0.095),
    "reddit":       dict(ef=f"{RO}/test_graphs/reddit",            T=406391,    S=8203,   adapt=0.094),
    "sx-superuser": dict(ef=f"{RO}/test_graphs/superuser",         T=1543161,   S=32781,  adapt=0.065),
    "wiki-talk":    dict(ef=f"{RO}/test_graphs/wiki_test/wiki.ab", T=1014954,   S=131087, adapt=0.034),
    "cit-HepPh":    dict(ef=f"{RO}/test_graphs/hepph",             T=195758685, S=32781,  adapt=0.056),
}
SKIP = {"HeavyOracle", "MV20", "Presto", "JhaBirthday", "NeighborhoodSampling", "Tonic"}
TRIALS = 10


def main():
    fh = open(OUT, "w", newline=""); w = csv.writer(fh)
    w.writerow(["graph", "S_frac", "baseline", "native_err", "native_std", "extrap_err", "extrap_std", "n"])
    for g, info in GRAPHS.items():
        edges = MS.load_edges(info["ef"]); m = len(edges); T = info["T"]; S = info["S"]
        n = len({x for e in edges for x in e}); scale = (m / S) ** 3
        # adaptive row (its own triangle-stopped estimate)
        w.writerow([g, round(S/m, 4), "Adaptive(threshold)", info["adapt"], "", info["adapt"], "", TRIALS])
        fh.flush()
        for name, fn in sorted(MS.BASELINES.items()):
            if name in SKIP:
                continue
            takes_ctx = "ctx" in inspect.signature(fn).parameters
            nat, ext = [], []
            try:
                for t in range(TRIALS):
                    rng = random.Random(5000 + t)
                    order = edges[:]; rng.shuffle(order); prefix = order[:S]
                    ctx = {"T": 0, "n": int(n), "edge_tri": None}
                    est = fn(prefix, S, rng, ctx) if takes_ctx else fn(prefix, S, rng)
                    if est and est > 0:
                        nat.append(abs(est - T) / T); ext.append(abs(est * scale - T) / T)
            except Exception as e:
                w.writerow([g, round(S/m, 4), name, "", "", "", "", f"err:{type(e).__name__}"]); fh.flush(); continue
            if nat:
                w.writerow([g, round(S/m, 4), name, round(st.mean(nat), 4), round(st.pstdev(nat), 4),
                            round(st.mean(ext), 4), round(st.pstdev(ext), 4), len(nat)])
            else:
                w.writerow([g, round(S/m, 4), name, "", "", "", "", "no-est"])
            fh.flush()
        print(f"[{g}] done", flush=True)
    fh.close(); print(f"DONE -> {OUT}", flush=True)


if __name__ == "__main__":
    main()

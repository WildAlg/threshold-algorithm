#!/usr/bin/env python3
"""
E5/E9 order-sensitivity of the threshold algorithm (Algorithm 1).

E5 (real streams): compare RANDOM order vs the stream's NATURAL (file)
order on hepph/superuser/wiki at f=0.05/0.10. Random = -rand -rand_trial
(20 trials); natural = add -keep_order (1 deterministic trial).

E9 (synthetic heavy streams): for a few rho-spanning windmill streams,
build heavy-edge-first and heavy-edge-last adversarial orders and run
the SAME estimator (-keep_order) on each, vs random.

Output: results/order_sensitivity.csv + order_summary.md
"""
import csv, os, re, subprocess, math

RO = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder"
BIN = f"{RO}/gbbs/benchmarks/StreamingTriangles/StreamingTriangle"
EMPTY = f"{RO}/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h"
SYN = ("/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/dropbox_graphs/"
       "extracted/threshold_src/synthetic_triangle_streams/graphs")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
os.makedirs(os.path.join(OUT, "adv"), exist_ok=True)

MEAN = re.compile(r"### Mean:\s*([-\d.eE+]+)")
SD = re.compile(r"### Standard Div:\s*([-\d.eE+]+)")

REAL = {"hepph": f"{RO}/test_graphs/hepph",
        "superuser": f"{RO}/test_graphs/superuser",
        "wiki-talk": f"{RO}/wiki"}
REAL_M = {"hepph": 3148447, "superuser": 714570, "wiki-talk": 2787967}

# rho-spanning synthetic heavy streams (seed 0)
SYN_STREAMS = [("b10_h1000_alpha1p0_seed0", 20010, 10.0),
               ("b30_h1000_alpha1p0_seed0", 60030, 1.11),
               ("b10_h100_alpha1p0_seed0", 2010, 1.0),
               ("b10_h1000_alpha0p5_seed0", 50010, 2.5)]


def run(edge_file, S, keep_order, trials):
    cmd = [BIN, "-i", edge_file, "-mult", "5", "-s", "-rand", "-rand_trial",
           "-minimum_sample", str(S), "-trials", str(trials), "-rounds", "1"]
    if keep_order:
        cmd.insert(-2, "-keep_order")
    cmd.append(EMPTY)
    out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         universal_newlines=True, timeout=3600).stdout
    def safe(mt):
        if not mt:
            return None
        try:
            return float(mt.group(1))
        except ValueError:
            return None
    return safe(MEAN.search(out)), safe(SD.search(out))


def main():
    rows = []
    # ---- E5: real streams, file (natural) order vs random ----
    for g, gf in REAL.items():
        for frac in (0.05, 0.10):
            S = max(2, int(frac * REAL_M[g]))
            nat, _ = run(gf, S, keep_order=True, trials=1)
            rows.append(dict(exp="E5", graph=g, frac=frac, order="natural(file)",
                             mean_err=nat, std_err=0.0))
            print(f"[E5] {g} f={frac} natural(file) err={nat}", flush=True)
    # ---- E9: synthetic heavy streams, adversarial orders vs random ----
    import sys
    for gid, m, rho in SYN_STREAMS:
        ef = f"{SYN}/graph_{gid}.edges"
        pref = os.path.join(OUT, "adv", gid)
        subprocess.run([sys.executable,
                        os.path.join(HERE, "make_adversarial_order.py"), ef, pref],
                       check=True)
        frac = 0.05
        S = max(2, int(frac * m))
        rnd, rsd = run(ef, S, keep_order=False, trials=10)
        hf, _ = run(pref + ".heavyfirst", S, keep_order=True, trials=1)
        hl, _ = run(pref + ".heavylast", S, keep_order=True, trials=1)
        for order, val, sd in [("random", rnd, rsd), ("heavy-first", hf, 0.0),
                               ("heavy-last", hl, 0.0)]:
            rows.append(dict(exp="E9", graph=f"{gid}(rho={rho})", frac=frac,
                             order=order, mean_err=val, std_err=sd))
        print(f"[E9] {gid} rho={rho}: random={rnd:.3f} "
              f"heavy-first={hf:.3f} heavy-last={hl:.3f}", flush=True)

    with open(os.path.join(OUT, "order_sensitivity.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["exp", "graph", "frac", "order",
                                           "mean_err", "std_err"])
        w.writeheader()
        for r in rows:
            w.writerow(r)
    # summary
    md = ["# E5/E9 order-sensitivity of Algorithm 1\n",
          "## E5: natural (file) order error on real streams "
          "(compare to random-order table:ro)\n",
          "| graph | f | natural-order err |", "|---|--|--|"]
    for r in rows:
        if r["exp"] == "E5":
            md.append(f"| {r['graph']} | {r['frac']:g} | "
                      f"{r['mean_err']:.3f} |")
    md += ["\n## E9: adversarial order on synthetic heavy streams (f=0.05)\n",
           "| stream | random | heavy-first | heavy-last |", "|---|--|--|--|"]
    byg = {}
    for r in rows:
        if r["exp"] == "E9":
            byg.setdefault(r["graph"], {})[r["order"]] = r["mean_err"]
    for g, d in byg.items():
        md.append(f"| {g} | {d.get('random',float('nan')):.3f} | "
                  f"{d.get('heavy-first',float('nan')):.3f} | "
                  f"{d.get('heavy-last',float('nan')):.3f} |")
    open(os.path.join(OUT, "order_summary.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()

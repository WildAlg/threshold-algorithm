#!/usr/bin/env python3
"""
Exp 1: ADAPTIVE space. Run the threshold algorithm WITHOUT giving it a
space fraction: fix the triangle threshold Q (via -mult, cutoff =
mult*ceil(log m)) and minimum_sample=1, so the stopping length S is
determined ADAPTIVELY by the data. Measure the realized S, S/m, and the
error of the Q*(m/S)^3 estimate. Sweep Q (mult) to trace the
self-selected space-accuracy curve.

Graphs: synthetic windmills (known T from metadata -> verify
S ~ m*(Q/T)^{1/3}) + the real streams. Real hepph uses -no_ground_truth
(its offline count is expensive; we report S only there).
"""
from __future__ import annotations
import argparse, csv, math, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting"
RO = f"{ROOT}/learning-triangles/RandomOrder"
BIN = f"{RO}/gbbs/benchmarks/StreamingTriangles/StreamingTriangle"
EMPTY = f"{RO}/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h"
META = f"{ROOT}/dropbox_graphs/extracted/threshold_src/synthetic_triangle_streams/metadata.csv"
GDIR = f"{ROOT}/dropbox_graphs/extracted/threshold_src/synthetic_triangle_streams/graphs"
OUT = f"{RO}/e7_heavy_edge/results"

MEAN = re.compile(r"### Mean:\s*([-\d.eE+]+)")
SD = re.compile(r"### Standard Div:\s*([-\d.eE+]+)")
EXACT = re.compile(r"### Exact Triangle Count:\s*(\d+)")
S_RE = re.compile(r"### S:\s*(\d+)")
MULTS = [2, 5, 10, 20, 50, 100, 200]


def run_one(job):
    label, ef, m, mult, knownT, use_gt, trials = job
    cmd = [BIN, "-i", ef, "-mult", str(mult), "-s", "-rand", "-rand_trial",
           "-seed", "42", "-minimum_sample", "1", "-trials", str(trials),
           "-rounds", "1"]
    if not use_gt:
        cmd.insert(2, "-no_ground_truth")
    cmd.append(EMPTY)
    try:
        out = subprocess.run(cmd, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, universal_newlines=True,
                             timeout=3600).stdout
    except subprocess.TimeoutExpired:
        return dict(graph=label, m=m, mult=mult, Q=mult*math.ceil(math.log(m)),
                    S_real="", S_frac="", mean_err="", std_err="",
                    exact_T="", knownT=knownT or "", ok="timeout")
    mean, sd = MEAN.search(out), SD.search(out)
    exacts, Ss = EXACT.findall(out), S_RE.findall(out)
    S = int(Ss[-1]) if Ss else 0
    return dict(
        graph=label, m=m, mult=mult, Q=mult*math.ceil(math.log(m)),
        S_real=S, S_frac=round(S/m, 5) if (m and S) else "",
        mean_err=(mean.group(1) if (use_gt and mean) else ""),
        std_err=(sd.group(1) if (use_gt and sd) else ""),
        exact_T=(exacts[-1] if (use_gt and exacts) else ""),
        knownT=knownT or "", ok="yes" if Ss else "parsefail")


def synth_subset():
    rows = list(csv.DictReader(open(META)))
    out = []
    for r in rows:
        if int(r["seed"]) != 0:
            continue
        if int(r["h"]) not in (100, 1000):    # the rho-relevant families
            continue
        if int(r["b"]) not in (10, 30):       # skip b=100 (redundant)
            continue
        if float(r["alpha_requested"]) == 0.01:  # skip huge low-rho graphs
            continue
        out.append((f"syn_b{r['b']}_h{r['h']}_a{r['alpha_requested']}",
                    os.path.join(os.path.dirname(os.path.dirname(GDIR)),
                                 r["edge_file"]),
                    int(r["num_edges"]), int(r["T"])))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=10)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default=f"{OUT}/adaptive.csv")
    args = ap.parse_args()

    jobs = []
    # synthetic (known T, with ground truth -- small/fast)
    for label, ef, m, T in synth_subset():
        for mult in MULTS:
            jobs.append((label, ef, m, mult, T, True, args.trials))
    # real graphs
    reals = [("superuser", f"{RO}/test_graphs/superuser", 714570, 1543161, True),
             ("wiki-talk", f"{RO}/wiki", 2787967, 8113676, True),
             ("hepph", f"{RO}/test_graphs/hepph", 3148447, 195758685, False)]
    for label, ef, m, T, gt in reals:
        for mult in MULTS:
            jobs.append((label, ef, m, mult, T, gt, args.trials))
    print(f"[adaptive] {len(jobs)} runs (minimum_sample=1, mults={MULTS})",
          flush=True)

    fields = ["graph", "m", "mult", "Q", "S_real", "S_frac", "mean_err",
              "std_err", "exact_T", "knownT", "ok"]
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    done = 0
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader()
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(run_one, j) for j in jobs]
            for fut in as_completed(futs):
                w.writerow(fut.result()); fh.flush(); done += 1
                if done % 20 == 0 or done == len(jobs):
                    print(f"[adaptive] {done}/{len(jobs)}", flush=True)
    print(f"[adaptive] DONE -> {args.out}", flush=True)


if __name__ == "__main__":
    main()

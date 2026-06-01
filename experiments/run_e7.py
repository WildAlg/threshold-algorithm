#!/usr/bin/env python3
"""
run_e7.py  --  E7 heavy-edge (rho = eta^3 / T^2) experiment driver.

Runs the GBBS threshold StreamingTriangle binary across the synthetic
windmill+disjoint-triangle streams, sweeping the space budget (as a
fraction of m via -minimum_sample) and the cutoff multiplier
(-mult, which sets cutoff = mult*ceil(log m) -- the Q/threshold knob).

For each (graph, mult, frac) it parses the binary's "### Mean:" /
"### Standard Div:" lines (mean relative error over -trials random
orderings) plus the per-run S (space used) and the self-computed exact
triangle count (cross-checked against metadata T).

Output CSV columns:
  graph_id, b, h, alpha, seed, T, T_heavy, T_light, eta, rho, m,
  mult, frac, minimum_sample, trials, mean_err, std_err,
  exact_count, S_last, ok

Usage:
  python run_e7.py --mults 5 --fracs 0.05 --trials 10 --workers 16 \
      --out results/e7_main.csv
"""
from __future__ import annotations
import argparse, csv, math, os, re, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting"
RO = f"{ROOT}/learning-triangles/RandomOrder"
BIN = f"{RO}/gbbs/benchmarks/StreamingTriangles/StreamingTriangle"
EMPTY = f"{RO}/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h"
META = f"{ROOT}/dropbox_graphs/extracted/threshold_src/synthetic_triangle_streams/metadata.csv"
GDIR = f"{ROOT}/dropbox_graphs/extracted/threshold_src/synthetic_triangle_streams/graphs"

MEAN_RE = re.compile(r"### Mean:\s*([-\d.eE+]+)")
SD_RE = re.compile(r"### Standard Div:\s*([-\d.eE+]+)")
EXACT_RE = re.compile(r"### Exact Triangle Count:\s*(\d+)")
S_RE = re.compile(r"### S:\s*(\d+)")


def run_one(job):
    gid, b, h, alpha, seed, T, Th, Tl, eta, rho, m, mult, frac, trials = job
    edge_file = f"{GDIR}/graph_{gid}.edges"
    S = max(2, int(frac * m))
    cmd = [BIN, "-i", edge_file, "-mult", str(mult), "-s", "-rand",
           "-rand_trial", "-minimum_sample", str(S), "-trials", str(trials),
           "-rounds", "1", EMPTY]
    t0 = time.time()
    try:
        out = subprocess.run(cmd, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL,
                             universal_newlines=True, timeout=1800).stdout
    except subprocess.TimeoutExpired:
        return dict(graph_id=gid, b=b, h=h, alpha=alpha, seed=seed, T=T,
                    T_heavy=Th, T_light=Tl, eta=eta, rho=rho, m=m, mult=mult,
                    frac=frac, minimum_sample=S, trials=trials, mean_err="",
                    std_err="", exact_count="", S_last="", ok="timeout",
                    wall_s=round(time.time()-t0, 2))
    mean = MEAN_RE.search(out)
    sd = SD_RE.search(out)
    exacts = EXACT_RE.findall(out)
    Ss = S_RE.findall(out)
    return dict(
        graph_id=gid, b=b, h=h, alpha=alpha, seed=seed, T=T, T_heavy=Th,
        T_light=Tl, eta=eta, rho=rho, m=m, mult=mult, frac=frac,
        minimum_sample=S, trials=trials,
        mean_err=mean.group(1) if mean else "",
        std_err=sd.group(1) if sd else "",
        exact_count=exacts[-1] if exacts else "",
        S_last=Ss[-1] if Ss else "",
        ok="yes" if mean else "parsefail",
        wall_s=round(time.time()-t0, 2),
    )


def build_jobs(mults, fracs, trials, graph_filter):
    rows = list(csv.DictReader(open(META)))
    jobs = []
    for r in rows:
        gid = r["graph_id"]
        if graph_filter and not graph_filter(r):
            continue
        for mult in mults:
            for frac in fracs:
                jobs.append((
                    gid, int(r["b"]), int(r["h"]), float(r["alpha_requested"]),
                    int(r["seed"]), int(r["T"]), int(r["T_heavy"]),
                    int(r["T_light"]), int(r["eta"]), float(r["rho"]),
                    int(r["num_edges"]), mult, frac, trials,
                ))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mults", default="5")
    ap.add_argument("--fracs", default="0.05")
    ap.add_argument("--trials", type=int, default=10)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-rho", type=float, default=None,
                    help="only graphs with rho >= this")
    ap.add_argument("--heavy-families", action="store_true",
                    help="only the h in {100,1000} families (rho-relevant)")
    args = ap.parse_args()

    mults = [int(x) for x in args.mults.split(",") if x.strip()]
    fracs = [float(x) for x in args.fracs.split(",") if x.strip()]

    def gf(r):
        if args.min_rho is not None and float(r["rho"]) < args.min_rho:
            return False
        if args.heavy_families and int(r["h"]) not in (100, 1000):
            return False
        return True

    jobs = build_jobs(mults, fracs, args.trials, gf)
    print(f"[e7] {len(jobs)} runs "
          f"(mults={mults}, fracs={fracs}, trials={args.trials}, "
          f"workers={args.workers})", flush=True)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    fields = ["graph_id", "b", "h", "alpha", "seed", "T", "T_heavy",
              "T_light", "eta", "rho", "m", "mult", "frac", "minimum_sample",
              "trials", "mean_err", "std_err", "exact_count", "S_last", "ok",
              "wall_s"]
    done = 0
    t_start = time.time()
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(run_one, j) for j in jobs]
            for fut in as_completed(futs):
                row = fut.result()
                w.writerow(row)
                fh.flush()
                done += 1
                if done % 25 == 0 or done == len(jobs):
                    el = time.time() - t_start
                    print(f"[e7] {done}/{len(jobs)} done "
                          f"({el:.0f}s elapsed)", flush=True)
    # sanity: exact_count vs metadata T mismatches
    bad = 0
    for r in csv.DictReader(open(args.out)):
        if r["exact_count"] and r["ok"] == "yes" and \
           int(r["exact_count"]) != int(r["T"]):
            bad += 1
    print(f"[e7] DONE. {done} rows -> {args.out}. "
          f"exact!=metadata mismatches: {bad}", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
run_real.py -- E1-thr-real: regenerate the threshold-algorithm
fixed-space accuracy table (table:ro) on the real temporal streams
using the rebuilt GBBS binary, plus realized stored-space S and
first-order wall/peak-RSS (E2/E3 first-order; clean E2/E3 needs binary
instrumentation, see instrument note).

Graphs (real test splits present on disk):
  hepph     -> test_graphs/hepph_test/hrand.ab
  superuser -> test_graphs/superuser_test/superrand.ab
  wiki-talk -> test_graphs/wiki_test/wiki.ab

For each (graph, frac) runs the binary with -minimum_sample=ceil(frac*m),
-mult, -rand -rand_trial, -trials N; parses Mean/Std error, realized S,
exact T; wraps in /usr/bin/time -v for peak RSS + wall.

Output CSV: graph, m, frac, mult, minimum_sample, trials, mean_err,
std_err, exact_T, S_real, S_frac_real, wall_s, peak_rss_mb, ok
"""
from __future__ import annotations
import argparse, csv, math, os, re, subprocess, time
from concurrent.futures import ProcessPoolExecutor, as_completed

RO = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder"
BIN = f"{RO}/gbbs/benchmarks/StreamingTriangles/StreamingTriangle"
EMPTY = f"{RO}/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h"

# FULL graphs (match table:graph-info m/T), per user directive to
# regenerate table:ro on the full streams rather than the test splits.
# Ground-truth T (counts.json): hepph 195,758,685 (m=3,148,447),
# superuser 1,543,161 (m=714,570), wiki-talk 1,014,954 (m=1,394,039 dedup).
GRAPHS = {
    "hepph": f"{RO}/test_graphs/hepph",
    "superuser": f"{RO}/test_graphs/superuser",
    # multi-edge wiki (m=2,787,967, T=8,113,676) — this is the version
    # table:ro was computed on (probe: f=0.05 -> 0.042 ~= published .04).
    # The dedup wiki.ab (m=1.39M, T=1.01M) gives higher error and is the
    # version used by table:baseline-frontier.
    "wiki-talk": f"{RO}/wiki",
    "wiki-dedup": f"{RO}/test_graphs/wiki_test/wiki.ab",
}

MEAN_RE = re.compile(r"### Mean:\s*([-\d.eE+]+)")
SD_RE = re.compile(r"### Standard Div:\s*([-\d.eE+]+)")
EXACT_RE = re.compile(r"### Exact Triangle Count:\s*(\d+)")
S_RE = re.compile(r"### S:\s*(\d+)")
STREAM_RE = re.compile(r"### Mean Stream ms:\s*([-\d.eE+]+)")
RSS_RE = re.compile(r"Maximum resident set size \(kbytes\):\s*(\d+)")


def count_lines(path):
    n = 0
    with open(path, "rb") as f:
        for _ in f:
            n += 1
    return n


def run_one(job):
    graph, path, m, frac, mult, trials = job
    S = max(2, int(math.ceil(frac * m)))
    cmd = ["/usr/bin/time", "-v", BIN, "-i", path, "-mult", str(mult),
           "-s", "-rand", "-rand_trial", "-minimum_sample", str(S),
           "-trials", str(trials), "-rounds", "1", EMPTY]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, universal_newlines=True,
                          timeout=7200)
    except subprocess.TimeoutExpired:
        return dict(graph=graph, m=m, frac=frac, mult=mult, minimum_sample=S,
                    trials=trials, mean_err="", std_err="", exact_T="",
                    S_real="", S_frac_real="", wall_s=round(time.time()-t0),
                    peak_rss_mb="", ok="timeout")
    out, err = p.stdout, p.stderr
    mean = MEAN_RE.search(out); sd = SD_RE.search(out)
    exacts = EXACT_RE.findall(out); Ss = S_RE.findall(out)
    stream = STREAM_RE.search(out)
    rss = RSS_RE.search(err)
    s_real = int(Ss[-1]) if Ss else 0
    stream_ms = float(stream.group(1)) if stream else None
    # throughput = stored edges processed per second in the streaming phase
    thr = round(s_real / (stream_ms / 1000.0)) if (stream_ms and s_real) else ""
    return dict(
        graph=graph, m=m, frac=frac, mult=mult, minimum_sample=S,
        trials=trials,
        mean_err=mean.group(1) if mean else "",
        std_err=sd.group(1) if sd else "",
        exact_T=exacts[-1] if exacts else "",
        S_real=s_real,
        S_frac_real=round(s_real / m, 4) if m and s_real else "",
        stream_ms=round(stream_ms, 1) if stream_ms is not None else "",
        edges_per_s=thr,
        wall_s=round(time.time() - t0, 1),
        peak_rss_mb=round(int(rss.group(1)) / 1024, 1) if rss else "",
        ok="yes" if mean else "parsefail",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fracs", default="0.05,0.10,0.15,0.20")
    ap.add_argument("--mult", type=int, default=5)
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--graphs", default="hepph,superuser,wiki-talk")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    fracs = [float(x) for x in args.fracs.split(",") if x.strip()]
    glist = [g.strip() for g in args.graphs.split(",") if g.strip()]
    sizes = {g: count_lines(GRAPHS[g]) for g in glist}
    print("[real] graph edge-line counts:", sizes, flush=True)

    jobs = []
    for g in glist:
        for frac in fracs:
            jobs.append((g, GRAPHS[g], sizes[g], frac, args.mult, args.trials))
    print(f"[real] {len(jobs)} runs (fracs={fracs}, mult={args.mult}, "
          f"trials={args.trials}, workers={args.workers})", flush=True)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    fields = ["graph", "m", "frac", "mult", "minimum_sample", "trials",
              "mean_err", "std_err", "exact_T", "S_real", "S_frac_real",
              "stream_ms", "edges_per_s", "wall_s", "peak_rss_mb", "ok"]
    done = 0
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(run_one, j) for j in jobs]
            for fut in as_completed(futs):
                row = fut.result()
                w.writerow(row); fh.flush()
                done += 1
                print(f"[real] {done}/{len(jobs)} {row['graph']} "
                      f"f={row['frac']} err={row['mean_err']} "
                      f"S/m={row['S_frac_real']} ok={row['ok']}", flush=True)
    print(f"[real] DONE -> {args.out}", flush=True)


if __name__ == "__main__":
    main()

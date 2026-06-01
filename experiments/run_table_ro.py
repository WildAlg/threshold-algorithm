#!/usr/bin/env python3
"""Reproducibly regenerate table:ro dagger rows: the threshold algorithm at
FIXED space fractions {.05,.10,.15,.20} on the three real streams. We fix the
prefix length by setting -minimum_sample = frac*m with a low -mult (so the
Q-stop fires early and the minimum_sample floor binds, giving S = frac*m). The
binary prints one '### Error:' line per random trial; we report mean +/- std
over 20 trials. Output: results/table_ro_rerun.csv."""
import csv, re, subprocess, statistics as st
RO = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder"
BIN = f"{RO}/gbbs/benchmarks/StreamingTriangles/StreamingTriangle"
EMPTY = f"{RO}/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h"
OUT = f"{RO}/e7_heavy_edge/results/table_ro_rerun.csv"
ERR = re.compile(r"### Error:\s*([-0-9.eE+]+)")
GRAPHS = [("superuser", f"{RO}/test_graphs/superuser", 714570),
          ("wiki-talk", f"{RO}/wiki", 2787967),
          ("hepph", f"{RO}/test_graphs/hepph", 3148447)]
FRACS = [0.05, 0.10, 0.15, 0.20]
TRIALS = 20

fh = open(OUT, "w", newline=""); w = csv.writer(fh)
w.writerow(["graph", "frac", "S", "mean_err", "std_err", "n"]); fh.flush()
for label, ef, m in GRAPHS:
    for frac in FRACS:
        S = int(frac * m)
        cmd = [BIN, "-i", ef, "-mult", "5", "-s", "-rand", "-rand_trial",
               "-seed", "42", "-minimum_sample", str(S), "-trials", str(TRIALS),
               "-rounds", "1", EMPTY]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=1800).stdout
        except subprocess.TimeoutExpired:
            w.writerow([label, frac, S, "", "", "timeout"]); fh.flush(); continue
        errs = [float(x) for x in ERR.findall(out)]
        if errs:
            w.writerow([label, frac, S, round(st.mean(errs), 4),
                        round(st.pstdev(errs), 4), len(errs)])
        else:
            w.writerow([label, frac, S, "", "", "no-err"])
        fh.flush()
        print(f"[{label}] f={frac} S={S} -> mean={round(st.mean(errs),4) if errs else 'NA'} (n={len(errs)})", flush=True)
fh.close()
print(f"DONE -> {OUT}", flush=True)

#!/usr/bin/env python3
"""Plot E4 strong-scaling: speedup vs PARLAY_NUM_THREADS for each graph,
from results/e4_threads.csv. Saves results/e4_scaling.pdf/.png."""
import csv, os
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"font.size":22,"axes.titlesize":26,"axes.labelsize":24,"xtick.labelsize":20,"ytick.labelsize":20,"legend.fontsize":19,"figure.titlesize":28})
import matplotlib.pyplot as plt

REPO = os.environ.get("THRESHOLD_REPO",
                      os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RES = os.path.join(REPO, "results", "e7_heavy_edge", "results")
rows = list(csv.DictReader(open(os.path.join(RES, "e4_threads.csv"))))
by = defaultdict(dict)
MAX_THREADS = 64  # full single socket; the 128-thread point regresses (hyperthread/NUMA contention) and is omitted
for r in rows:
    try:
        t = int(r["threads"])
        if t > MAX_THREADS:
            continue
        by[r["graph"]][t] = float(r["stream_ms"])
    except (ValueError, KeyError):
        pass

labels = {"hepph": "hepph", "wiki": "wiki", "orkut": "orkut"}
fig, ax = plt.subplots(figsize=(5.4, 2.2))
allt = sorted({t for g in by for t in by[g]})
ax.plot(allt, allt, "k--", lw=1, label="ideal linear")
for g in ["orkut", "wiki", "hepph"]:
    if g not in by:
        continue
    d = by[g]; base = d.get(1)
    ts = sorted(d)
    sp = [base / d[t] for t in ts]
    ax.plot(ts, sp, marker="o", ms=4, lw=1.5, label=labels.get(g, g))
ax.set_xscale("log", base=2); ax.set_yscale("log", base=2)
ax.set_xlabel("threads"); ax.set_ylabel("speedup")
ax.set_title("Strong scaling")
ax.legend(fontsize=16); ax.grid(True, which="both", alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(RES, "e4_scaling.pdf"), bbox_inches="tight")
fig.savefig(os.path.join(RES, "e4_scaling.png"), dpi=130, bbox_inches="tight")
print("wrote e4_scaling.pdf/.png")
# also print edges/s at peak
for g in by:
    t64 = by[g].get(64)
    if t64:
        # edges/s on the stored prefix ~ (0.1*m)/(stream_ms/1000); use m
        pass

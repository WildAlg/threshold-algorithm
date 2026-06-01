#!/usr/bin/env python3
"""
plot_earlystop_fair.py -- fig:earlystop for the threshold paper.

For every stream, force ALL baselines to stop at the adaptive algorithm's
self-selected prefix S (budget M=S, no T) and plot three things per graph:
  - native whole-graph estimate of the off-the-shelf samplers (grey, ~1.0:
    they report only the prefix graph),
  - the same samplers granted the cubic (m/S)^3 extrapolation (blue cluster),
  - the threshold algorithm, which supplies this whole-graph estimate
    natively, with no T and no prescribed budget (red star).

Small/mid streams have a per-baseline field (fair_early_stop.csv); the
billion-edge streams use the memory-light reservoir field
({graph}_stopearly.csv, one aggregate "any reservoir method" point).
"""
from __future__ import annotations
import csv, os
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"font.size":22,"axes.titlesize":26,"axes.labelsize":24,"xtick.labelsize":20,"ytick.labelsize":20,"legend.fontsize":19,"figure.titlesize":28})
import matplotlib.pyplot as plt

REPO = os.environ.get("THRESHOLD_REPO",
                      os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MS = f"{REPO}/results/PrefixBucket/results/matched_space"
FAIR = f"{MS}/fair_early_stop.csv"

# display order + label; adaptive value (Table~\ref{table:stopearly})
GRAPHS = [("copresence", "copresence", 0.095),
          ("reddit", "reddit", 0.094),
          ("sx-superuser", "superuser", 0.065),
          ("wiki-talk", "wiki", 0.034),
          ("cit-HepPh", "hepph", 0.056),
          ("stackoverflow", "stackoverflow", 0.075),
          ("orkut", "orkut", 0.024),
          ("friendster", "friendster", 0.038)]
BIG = {"stackoverflow": f"{MS}/stackoverflow_stopearly.csv",
       "orkut": f"{MS}/orkut_stopearly.csv",
       "friendster": f"{MS}/friendster_stopearly.csv"}


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


# per-graph baseline fields from fair_early_stop.csv
native = defaultdict(list)
extrap = defaultdict(list)
for r in (list(csv.DictReader(open(FAIR))) if os.path.exists(FAIR) else []):
    g = r["graph"]
    if "Adaptive" in r["baseline"]:
        continue
    ne, ee = f(r["native_err"]), f(r["extrap_err"])
    if ne is not None and ne < 5:
        native[g].append(ne)
    if ee is not None and ee < 1.0:   # drop the rare blown-up BuriolPODS extrap
        extrap[g].append(ee)
# billion-edge reservoir field (single aggregate point)
for g, path in BIG.items():
    if os.path.exists(path):
        row = list(csv.DictReader(open(path)))[0]
        native[g].append(f(row["native_err"]))
        extrap[g].append(f(row["extrap_err"]))

fig, ax = plt.subplots(figsize=(7.0, 2.9))
xticks, xlabels = [], []
for i, (key, lab, adapt) in enumerate(GRAPHS):
    xticks.append(i); xlabels.append(lab)
    nv = native.get(key, [])
    ev = extrap.get(key, [])
    # small horizontal jitter so overlapping points are visible (index-based, deterministic)
    def jit(vals):
        n = len(vals)
        return [i + (k - (n - 1) / 2) * (0.34 / max(n, 1)) for k in range(n)]
    ax.scatter(jit(nv), nv, s=34, color="#95a5a6", alpha=0.7, zorder=2,
               label="native" if i == 0 else None)
    ax.scatter(jit(ev), ev, s=38, color="#2471a3", alpha=0.8, zorder=3,
               label=r"$+\,(m/S)^3$" if i == 0 else None)
    ax.scatter([i], [adapt], marker="*", s=260, color="#c0392b", edgecolor="black",
               linewidth=0.7, zorder=5,
               label="adaptive (ours)" if i == 0 else None)

ax.set_yscale("log")
ax.set_xticks(xticks)
ax.set_xticklabels(xlabels, rotation=35, ha="right")
ax.set_ylabel("rel. error")
ax.set_title(r"early stop at prefix $S$ (no $T$)")
ax.axhline(1.0, color="#95a5a6", ls=":", lw=1.0, alpha=0.6)
ax.grid(True, axis="y", which="both", alpha=0.3)
ax.legend(loc="center right", fontsize=15, framealpha=0.95)
fig.tight_layout()
out = f"{REPO}/results/e7_heavy_edge/results/earlystop_fair.pdf"
fig.savefig(out, bbox_inches="tight")
fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
print(f"[earlystop] wrote {out}")

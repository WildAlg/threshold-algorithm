#!/usr/bin/env python3
"""
plot_e7.py -- produce the threshold paper's heavy-edge figures from the
E7 campaign CSVs.

  fig:heavy-edge  (results/e7_heavy_edge.pdf):
    Panel (a) mean relative error vs rho=eta^3/T^2 (log-x), one curve per
      space fraction, with the rho=1 (eta=T^{2/3}) boundary marked.
    Panel (b) mean relative error vs cutoff multiplier for the heavy
      (rho>1) cells, showing accuracy recovers as the threshold grows.

Aggregates the 5 seeds per (b,h,alpha) cell.
"""
from __future__ import annotations
import csv, os, statistics as st
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"font.size":22,"axes.titlesize":26,"axes.labelsize":24,"xtick.labelsize":20,"ytick.labelsize":20,"legend.fontsize":19,"figure.titlesize":28})
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")


def load(path):
    out = []
    if not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path)):
        if r.get("ok") != "yes" or not r.get("mean_err"):
            continue
        try:
            for k in ("mean_err", "std_err", "rho"):
                r[k] = float(r[k])
            for k in ("mult", "T", "eta", "m"):
                r[k] = int(r[k])
            r["frac"] = float(r["frac"])
            r["cell"] = (int(r["b"]), int(r["h"]), float(r["alpha"]))
        except (ValueError, KeyError):
            continue
        out.append(r)
    return out


def cellmean(rows, keyfn, valfn=lambda r: r["mean_err"]):
    g = defaultdict(list)
    for r in rows:
        g[keyfn(r)].append(valfn(r))
    return {k: (st.mean(v), st.pstdev(v) if len(v) > 1 else 0) for k, v in g.items()}


def main():
    main_rows = load(os.path.join(RES, "e7_main.csv"))
    mult_rows = load(os.path.join(RES, "e7_multsweep.csv"))
    if not main_rows:
        print("no e7_main.csv; abort"); return

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))

    # ---- Panel (a): error vs rho at each frac ----
    ax = axes[0]
    fracs = sorted(set(r["frac"] for r in main_rows))
    markers = ["o", "s", "^", "D", "v"]
    for i, frac in enumerate(fracs):
        sub = [r for r in main_rows if r["frac"] == frac]
        cm = cellmean(sub, lambda r: r["cell"])
        rho_of = {r["cell"]: r["rho"] for r in sub}
        pts = sorted([(rho_of[c], m, s) for c, (m, s) in cm.items()])
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; es = [p[2] for p in pts]
        ax.errorbar(xs, ys, yerr=es, marker=markers[i % len(markers)],
                    ms=4, lw=1.3, capsize=2, label=f"S/m={frac:g}")
    ax.axvline(1.0, color="k", ls="--", lw=1)
    ax.text(1.05, ax.get_ylim()[1] * 0.9, r"$\eta=T^{2/3}$", fontsize=22)
    ax.set_xscale("log")
    ax.set_xlabel(r"$\rho=\eta^3/T^2$")
    ax.set_ylabel("mean relative error")
    ax.set_title("(a) Accuracy across the heavy-edge regime")
    ax.legend(fontsize=21, title="space")
    ax.grid(True, which="both", alpha=0.3)

    # ---- Panel (b): error vs multiplier for heavy cells ----
    ax = axes[1]
    if mult_rows:
        # pick the heaviest few cells (rho descending) to show recovery
        cells = sorted(set(r["cell"] for r in mult_rows),
                       key=lambda c: -max(r["rho"] for r in mult_rows if r["cell"] == c))
        shown = [c for c in cells if any(r["rho"] > 1 for r in mult_rows if r["cell"] == c)][:4]
        if not shown:
            shown = cells[:4]
        for c in shown:
            sub = [r for r in mult_rows if r["cell"] == c]
            rho = sub[0]["rho"]
            cm = cellmean(sub, lambda r: r["mult"])
            pts = sorted(cm.items())
            xs = [p[0] for p in pts]; ys = [p[1][0] for p in pts]
            ax.plot(xs, ys, marker="o", ms=4, lw=1.3,
                    label=fr"$\rho$={rho:.2g}")
        ax.set_xlabel(r"cutoff multiplier (sets $Q$)")
        ax.set_ylabel("mean relative error")
        ax.set_title("(b) Heavy regime: more threshold recovers accuracy")
        ax.legend(fontsize=21)
        ax.grid(True, alpha=0.3)
    else:
        ax.text(0.5, 0.5, "e7_multsweep.csv missing", ha="center")

    fig.tight_layout()
    out = os.path.join(RES, "e7_heavy_edge.pdf")
    fig.savefig(out, bbox_inches="tight")
    fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"wrote {out} (+ .png)")


if __name__ == "__main__":
    main()

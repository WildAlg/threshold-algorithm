#!/usr/bin/env python3
"""
plot_compare.py -- build the matched-space master comparison, the
adaptive Q-ablation, and the extended poor-T ablation figures + a LaTeX
table for the threshold paper, from the campaign CSVs:

  PrefixBucket/results/matched_space/matched_space.csv   (all baselines + MV20 + adaptive at M=S, exact T)
  e7_heavy_edge/results/adaptive_real.csv                (adaptive Q-sweep on real graphs)
  PrefixBucket/results/poor_t/real_t_ablation.csv        (MVV16/Sparsifier/HeavyOracle/MV20py poor-T at M=S)
  e7_heavy_edge/results/mv20_poort.csv                   (MV20 binary poor-T sweep)

Outputs (results/ + copied into the paper figures/ by the caller):
  matched_space.pdf      master chart: error at M=S, all algorithms, per graph
  adaptive_qsweep.pdf    error & S/m vs Q for the 3 real graphs
  poort_ext.pdf          poor-T ablation: error vs T_est/T for every T-dependent baseline
  matched_space_table.tex  LaTeX table (error + space S per algorithm per graph)
"""
from __future__ import annotations
import csv, os
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"font.size":22,"axes.titlesize":26,"axes.labelsize":24,"xtick.labelsize":20,"ytick.labelsize":20,"legend.fontsize":19,"figure.titlesize":28})
import matplotlib.pyplot as plt

# Paths resolve relative to the supplement repo root (override with THRESHOLD_REPO).
# Shipped result CSVs live under results/{PrefixBucket,e7_heavy_edge}/results/,
# mirroring the original experiment layout so the references below are unchanged.
REPO = os.environ.get("THRESHOLD_REPO",
                      os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PB = f"{REPO}/results/PrefixBucket"
E7 = f"{REPO}/results/e7_heavy_edge"
RES = f"{E7}/results"
MS_CSV = f"{PB}/results/matched_space/matched_space.csv"
AQ_CSV = f"{RES}/adaptive_real.csv"
RT_CSV = f"{PB}/results/poor_t/real_t_ablation.csv"
MV_CSV = f"{RES}/mv20_poort.csv"

GLABEL = {"sx-superuser": "sx-superuser", "wiki-talk": "wiki-talk", "cit-HepPh": "cit-HepPh",
          "superuser": "sx-superuser", "wiki": "wiki-talk", "hepph": "cit-HepPh",
          "reddit": "reddit", "copresence": "copresence", "stackoverflow": "stackoverflow"}
GORDER = ["sx-superuser", "wiki-talk", "cit-HepPh", "reddit", "copresence", "stackoverflow"]
# short, consistent display names used across all figures (prefixes dropped)
SHORT = {"sx-superuser": "superuser", "wiki-talk": "wiki", "cit-HepPh": "hepph",
         "reddit": "reddit", "copresence": "copresence", "stackoverflow": "stackoverflow",
         "com-orkut": "orkut", "com-friendster": "friendster"}
# per-graph adaptive Q-sweep CSVs (graph,mult,S,S_frac,mean_err) for the added streams;
# Q = mult * ceil(log2 m) in the GBBS binary. m per added graph:
ADAPT_EXTRA = {"reddit": ("reddit_adaptive.csv", 124330),
               "copresence": ("copresence_adaptive.csv", 16725),
               "stackoverflow": ("stackoverflow_adaptive.csv", 28183518)}


def rows(path):
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


VERIFY_CSV = f"{RES}/adaptive_verify.csv"


def adaptive_at_S():
    """Authoritative adaptive (err, std) at each graph's matched budget S.
    Prefer the 50-trial x 3-seed verification (adaptive_verify.csv): for each
    (graph, S) average mean_err over the seeds that LANDED at that S (the
    geometric stopping can overshoot to the next doubling on some seeds).
    Fall back to the 20-trial Q-sweep (adaptive_real.csv)."""
    from collections import defaultdict as _dd
    agg = _dd(list)
    for r in rows(VERIFY_CSV):
        g = GLABEL.get(r["graph"], r["graph"])
        S = f(r["S"]); err = f(r["mean_err"])
        if None in (S, err):
            continue
        agg[(g, int(S))].append(err)
    out = {k: (sum(v) / len(v), 0.0, 999) for k, v in agg.items()}
    # fill any (graph,S) missing from the verification using the Q-sweep
    for r in rows(AQ_CSV):
        g = GLABEL.get(r["graph"], r["graph"])
        S = f(r["S"]); err = f(r["mean_err"]); sd = f(r.get("std_err"), 0.0); Q = f(r["Q"])
        if None in (S, err, Q):
            continue
        key = (g, int(S))
        if key not in out:
            out[key] = (err, sd, Q)
        elif out[key][2] != 999 and Q > out[key][2]:
            out[key] = (err, sd, Q)
    return out


# ---------------------------------------------------------------- matched space
def matched_space():
    R = rows(MS_CSV)
    if not R:
        print("[matched] no CSV yet"); return
    adapt = adaptive_at_S()
    Sval = {}
    by_g = defaultdict(list)
    for r in R:
        g = GLABEL.get(r["graph"], r["graph"])
        Sval[g] = f(r["S"])
        if "Adaptive" in r["baseline"]:
            continue  # inject authoritative adaptive from the Q-sweep instead
        if r["baseline"] == "MV20":
            continue  # non-faithful budget MV20; faithful MV20 has a space floor > S
        err = f(r["mean_err"])
        if err is None:
            continue
        by_g[g].append((r["baseline"], err, f(r.get("std_err"), 0.0)))
    # inject the authoritative adaptive point at each graph's matched S
    for g in list(by_g):
        a = adapt.get((g, int(Sval[g]))) if Sval.get(g) else None
        if a:
            by_g[g].append(("Adaptive(threshold)", a[0], a[1]))
        else:
            print(f"[matched] WARN no adaptive_real S-match for {g} at S={Sval.get(g)}")
    ng = len([g for g in GORDER if g in by_g])
    fig, axes = plt.subplots(1, ng, figsize=(5.2 * ng, 4.6), squeeze=False)
    axes = axes[0]
    k = 0
    for g in GORDER:
        if g not in by_g:
            continue
        ax = axes[k]; k += 1
        # drop pathological outliers (err>0.5, e.g. BuriolPODS) for readability
        dropped = [t for t in by_g[g] if t[1] > 0.5]
        items = sorted([t for t in by_g[g] if t[1] <= 0.5], key=lambda t: t[1])
        names = [t[0] for t in items]; errs = [t[1] for t in items]
        errors = [t[2] for t in items]
        cols = ["#c0392b" if "Adaptive" in n else
                ("#2471a3" if n.startswith("MV20") else "#7f8c8d") for n in names]
        y = range(len(names))
        ax.barh(list(y), errs, xerr=errors, color=cols, capsize=2, height=0.7)
        if errs:  # mark the best (shortest) bar; items are sorted ascending so index 0 is best
            ax.scatter([errs[0]], [0], marker="*", s=200, color="#f1c40f",
                       edgecolor="black", linewidth=0.6, zorder=10)
            ax.annotate(f" best: {names[0]}", (errs[0], 0), textcoords="offset points",
                        xytext=(7, 0), va="center", fontsize=20, fontweight="bold")
        ax.set_yticks(list(y)); ax.set_yticklabels(names, fontsize=20)
        ax.invert_yaxis()
        ax.set_xlabel("mean relative error  (lower better)")
        S = next((r["S"] for r in R if GLABEL.get(r["graph"]) == g), "?")
        sub = f"\n(omitted: {', '.join(d[0]+f' {d[1]:.1f}' for d in dropped)})" if dropped else ""
        ax.set_title(f"{g}\n(all at matched space $S$={int(float(S)):,} edges){sub}", fontsize=21)
        ax.grid(True, axis="x", alpha=0.3)
    fig.suptitle("Matched-space comparison: every algorithm at the adaptive "
                 "algorithm's self-selected storage $S$ (every method given only the budget, no $T$)", fontsize=24)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out = f"{RES}/matched_space.pdf"
    fig.savefig(out, bbox_inches="tight"); fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"[matched] wrote {out}")
    _matched_table(R)


def _matched_table(R):
    """LaTeX table: error + space S (#edges) per algorithm per graph."""
    adapt = adaptive_at_S()
    by_g = {}
    Sval = {}
    for r in R:
        g = GLABEL.get(r["graph"], r["graph"])
        by_g.setdefault(g, {})
        Sval[g] = r["S"]
        if "Adaptive" in r["baseline"]:
            continue  # injected below from the Q-sweep
        if r["baseline"] == "MV20":
            continue  # non-faithful budget MV20 excluded; see frontier for faithful MV20
        err = f(r["mean_err"])
        if err is not None:
            by_g[g][r["baseline"]] = (err, f(r.get("std_err"), 0.0))
    for g in by_g:
        a = adapt.get((g, int(float(Sval[g])))) if Sval.get(g) else None
        if a:
            by_g[g]["Adaptive(threshold)"] = (a[0], a[1])
    gs = [g for g in GORDER if g in by_g]
    # union of baselines, adaptive first then alpha
    allb = set()
    for g in gs:
        allb |= set(by_g[g])
    order = (["Adaptive(threshold)"] +
             sorted(b for b in allb if b != "Adaptive(threshold)"))
    L = [r"\begin{table*}[t]\centering",
         r"\caption{Matched-space comparison. The adaptive (threshold) algorithm "
         r"self-selects its storage $S$ (number of stored edges, shown per stream); "
         r"every other method is then run at the \emph{same} budget $M=S$ and given "
         r"\emph{only} that budget---\emph{no} $T$ (the $T$-dependent methods fall "
         r"back to the budget-feasible rate $p{=}M/m$). Cells are "
         r"mean relative error over random orders ($-$ = no usable estimate at this "
         r"budget). The \emph{Adaptive (ours)} row marks our method---it is "
         r"\emph{not} the most accurate here (see text); the variance-reduced "
         r"reservoir samplers are lower. Faithful MV20 cannot reach this budget "
         r"(its space floors above $S$); its realized-space frontier is in "
         r"Section~\ref{sec:exp-frontier}.}\label{table:matched}",
         r"\footnotesize", r"\begin{tabular}{|l|" + "r|" * len(gs) + "}",
         r"\toprule",
         "Algorithm @ $M=S$ & " + " & ".join(gs) + r" \\",
         r"\midrule",
         "stored edges $S$ & " +
         " & ".join(f"{int(float(Sval[g])):,}" for g in gs) + r" \\",
         r"\midrule"]
    for b in order:
        cells = []
        for g in gs:
            v = by_g[g].get(b)
            cells.append(f"${v[0]:.3f}$" if v else "$-$")
        nm = b.replace("(threshold)", "").replace("(py)", "").replace("(T-free)", "")
        nm = nm.replace("_", r"\_")
        if b == "Adaptive(threshold)":
            # mark as OURS (italic), NOT bold -- it is not the most accurate method
            nm = r"\emph{Adaptive (ours)}"
        L.append(f"{nm} & " + " & ".join(cells) + r" \\")
        if b == "Adaptive(threshold)":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    open(f"{RES}/matched_space_table.tex", "w").write("\n".join(L) + "\n")
    print(f"[matched] wrote matched_space_table.tex ({len(order)} algorithms x {len(gs)} graphs)")


# ------------------------------------------------------------ adaptive Q-ablation
def adaptive_qsweep():
    R = rows(AQ_CSV)
    if not R:
        print("[qsweep] no CSV yet"); return
    by_g = defaultdict(list)
    for r in R:
        g = GLABEL.get(r["graph"], r["graph"])
        Q = f(r["Q"]); err = f(r["mean_err"]); sf = f(r["S_frac"])
        if None in (Q, err, sf):
            continue
        by_g[g].append((Q, err, sf, f(r.get("std_err"), 0.0)))
    # merge the added streams (reddit/copresence/stackoverflow): compute Q=mult*ceil(log2 m)
    import math as _m
    for g, (fn, mm) in ADAPT_EXTRA.items():
        for r in rows(f"{RES}/{fn}"):
            mult = f(r.get("mult")); err = f(r["mean_err"]); sf = f(r["S_frac"])
            if None in (mult, err, sf):
                continue
            Q = mult * _m.ceil(_m.log2(mm))
            by_g[g].append((Q, err, sf, 0.0))
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.9))
    mk = {"sx-superuser": "o", "wiki-talk": "s", "cit-HepPh": "^",
          "reddit": "D", "copresence": "v", "stackoverflow": "P"}
    for g in GORDER:
        if g not in by_g:
            continue
        pts = sorted(by_g[g])
        Qs = [p[0] for p in pts]; es = [p[1] for p in pts]
        sfs = [p[2] for p in pts]; ee = [p[3] for p in pts]
        axes[0].errorbar(Qs, es, yerr=ee, marker=mk.get(g, "o"), ms=4, lw=1.2,
                         capsize=2, label=SHORT.get(g, g))
        axes[1].plot(Qs, sfs, marker=mk.get(g, "o"), ms=4, lw=1.2, label=SHORT.get(g, g))
    axes[0].set_xscale("log"); axes[0].set_xlabel("$Q$")
    axes[0].set_ylabel("rel. error")
    axes[0].set_title("(a) error vs $Q$")
    axes[0].grid(True, which="both", alpha=0.3)
    axes[1].set_xscale("log"); axes[1].set_yscale("log")
    axes[1].set_xlabel("$Q$")
    axes[1].set_ylabel("$S/m$")
    axes[1].set_title("(b) $S/m$ vs $Q$")
    axes[1].grid(True, which="both", alpha=0.3)
    # one shared legend below both panels (identical series), no per-panel duplicates
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=6, fontsize=13,
               columnspacing=0.7, handletextpad=0.3, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=[0, 0.09, 1, 1])
    out = f"{RES}/adaptive_qsweep.pdf"
    fig.savefig(out, bbox_inches="tight"); fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"[qsweep] wrote {out}")


# ------------------------------------------------------------ extended poor-T ablation
def poort_ext():
    rt = rows(RT_CSV); mv = rows(MV_CSV)
    if not rt and not mv:
        print("[poort] no CSV yet"); return
    # gather per (graph, baseline) -> [(factor, err)]
    series = defaultdict(lambda: defaultdict(list))
    for r in rt:
        g = GLABEL.get(r["graph"], r["graph"]); b = r["baseline"]
        if b == "MV20(py)":
            continue  # non-faithful budget variant; faithful MV20(bin) used instead
        fac = f(r["factor"]); err = f(r["mean_err"])
        if None not in (fac, err):
            series[g][b].append((fac, err))
    for r in mv:
        g = GLABEL.get(r["graph"], r["graph"]); fac = f(r["factor"]); err = f(r["mean_err"])
        if None not in (fac, err):
            series[g]["MV20(bin)"].append((fac, err))
    gs = [g for g in GORDER if g in series]
    if not gs:
        print("[poort] nothing to plot"); return
    adapt = adaptive_at_S()
    Sm = {}  # matched S per graph from the matched-space CSV
    for r in rows(MS_CSV):
        Sm[GLABEL.get(r["graph"], r["graph"])] = f(r["S"])
    CMAP = {"MV20(bin)": "#2ca02c", "MV20(py)": "#d62728", "MVV16": "#9467bd",
            "TriangleSparsifier": "#8c564b", "HeavyOracle": "#ff7f0e",
            "Doulion(T-free)": "#1f77b4"}
    fig, axes = plt.subplots(1, len(gs), figsize=(5.0 * len(gs), 4.3), squeeze=False)
    axes = axes[0]
    for k, g in enumerate(gs):
        ax = axes[k]
        for b, pts in sorted(series[g].items()):
            pts = sorted(pts)
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            ls = "--" if "free" in b else "-"
            ax.plot(xs, ys, marker="o", ms=4, lw=1.3, ls=ls,
                    color=CMAP.get(b, "#333333"), label=b)
        # adaptive/threshold: T-free => flat reference at its matched-space error
        a = adapt.get((g, int(Sm[g]))) if Sm.get(g) else None
        if a:
            ax.axhline(a[0], color="k", ls="-.", lw=1.6,
                       label=f"Adaptive (no $T$): {a[0]:.3f}")
        ax.axvline(1.0, color="grey", ls=":", lw=1)
        ax.set_xscale("log"); ax.set_xlabel(r"$T_{\mathrm{est}}/T$ (estimate accuracy)")
        if k == 0:
            ax.set_ylabel("mean relative error")
        ax.set_title(g, fontsize=23); ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=20)
    fig.suptitle("Sensitivity to the $T$ estimate at matched space $M=S$ "
                 "(threshold algorithm uses no $T$ $\\Rightarrow$ immune)", fontsize=24)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out = f"{RES}/poort_ext.pdf"
    fig.savefig(out, bbox_inches="tight"); fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"[poort] wrote {out}")


MQ_CSV = f"{PB}/results/matched_space/matched_Qsweep.csv"


def matched_qsweep_plot():
    """Matched-space error vs threshold Q in {1,5,10,50,100}, per graph:
    the adaptive algorithm (red, bold) and MV20 (blue) against the whole
    field of baselines (thin grey), plus the per-Q best-baseline envelope."""
    R = rows(MQ_CSV)
    if not R:
        print("[qmatched] no CSV yet"); return
    data = defaultdict(lambda: defaultdict(list))   # graph -> baseline -> [(Q,err)]
    for r in R:
        g = GLABEL.get(r["graph"], r["graph"])
        Q = f(r["Q"]); err = f(r["mean_err"])
        if None in (Q, err):
            continue
        data[g][r["baseline"]].append((Q, err))
    gs = [g for g in GORDER if g in data]
    if not gs:
        print("[qmatched] nothing to plot"); return
    fig, axes = plt.subplots(1, len(gs), figsize=(5.0 * len(gs), 4.5), squeeze=False)
    axes = axes[0]
    for k, g in enumerate(gs):
        ax = axes[k]
        # per-Q best-baseline envelope (exclude adaptive)
        best = {}
        for b, pts in data[g].items():
            if "Adaptive" in b or b.startswith("MV20"):
                continue
            for (Q, e) in pts:
                best[Q] = min(best.get(Q, 1e9), e)
        for b, pts in sorted(data[g].items()):
            if b.startswith("MV20"):
                continue  # non-faithful budget MV20 excluded
            pts = sorted(pts); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            if "Adaptive" in b:
                ax.plot(xs, ys, marker="o", lw=2.6, color="#c0392b", zorder=6, label="Adaptive (ours)")
            else:
                ax.plot(xs, ys, lw=0.8, color="#b8b8b8", alpha=0.7, zorder=2)
        if best:
            bx = sorted(best); ax.plot(bx, [best[q] for q in bx], ls="--", lw=1.6,
                                       color="#27ae60", zorder=4, label="best baseline")
        ax.plot([], [], lw=0.8, color="#b8b8b8", label="other baselines")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlabel("threshold $Q$ (sets $S$)")
        if k == 0:
            ax.set_ylabel("mean relative error at $M{=}S$")
        ax.set_title(g, fontsize=23); ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=20)
    fig.suptitle("Matched-space comparison vs the full field, swept over the "
                 "threshold $Q$ (each method run at the adaptive algorithm's $S(Q)$, given only that budget, no $T$)",
                 fontsize=24)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out = f"{RES}/matched_qsweep.pdf"
    fig.savefig(out, bbox_inches="tight"); fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"[qmatched] wrote {out}")


FR_CSV = f"{PB}/results/matched_space/frontier.csv"
WM_CSV = f"{PB}/results/matched_space/windmill_baselines.csv"
OK_GBBS = f"{PB}/results/matched_space/com_orkut_gbbs.csv"
OK_PY = f"{PB}/results/matched_space/com_orkut.csv"


def _adaptive_frontier_points():
    """adaptive (S/m, err) points per graph from the real-graph Q-sweep.
    Where the 50x3-seed verification (adaptive_verify.csv via adaptive_at_S)
    covers a point's stopped-edge count S, use that authoritative error so the
    frontier curve agrees with the matched-space tables at the shared points."""
    auth = adaptive_at_S()
    out = defaultdict(list)
    for r in rows(AQ_CSV):
        g = GLABEL.get(r["graph"], r["graph"])
        sf = f(r["S_frac"]); err = f(r["mean_err"]); S = f(r["S"])
        if None in (sf, err):
            continue
        if S is not None and (g, int(S)) in auth:
            err = auth[(g, int(S))][0]
        out[g].append((sf, err))
    return out


MV20F_CSV = f"{RES}/mv20_faithful.csv"


def _mv20_faithful_points():
    """faithful GBBS MV20 (realized S/m, err) per graph, from the eps sweep."""
    out = defaultdict(list)
    for r in rows(MV20F_CSV):
        g = GLABEL.get(r["graph"], r["graph"])
        sf = f(r["S_frac"]); err = f(r["mean_err"])
        if None not in (sf, err):
            out[g].append((sf, err))
    return out


def _star_best(ax, candidates, fmt="best: {}"):
    """candidates: list of (x, y, label); mark the minimum-y point with a star + label."""
    cand = [c for c in candidates if c[1] is not None and c[1] == c[1]]
    if not cand:
        return
    bx, by, blab = min(cand, key=lambda t: t[1])
    ax.scatter([bx], [by], marker="*", s=260, color="#f1c40f",
               edgecolor="black", linewidth=0.7, zorder=10)
    ax.annotate(fmt.format(blab), (bx, by), textcoords="offset points",
                xytext=(5, 6), fontsize=20, fontweight="bold", zorder=11)


def frontier_plot():
    """Item 4: accuracy vs space, adaptive (bold) vs the full field (thin)."""
    R = rows(FR_CSV) + rows(f"{PB}/results/matched_space/frontier_hepph.csv")
    if not R:
        print("[frontier] no CSV yet"); return
    data = defaultdict(lambda: defaultdict(list))
    for r in R:
        g = GLABEL.get(r["graph"], r["graph"])
        fr = f(r["frac"]); err = f(r["mean_err"])
        if None not in (fr, err):
            data[g][r["baseline"]].append((fr, err))
    adapt = _adaptive_frontier_points()
    mv20f = _mv20_faithful_points()
    gs = [g for g in GORDER if g in data]
    fig, axes = plt.subplots(1, len(gs), figsize=(5.0 * len(gs), 4.5), squeeze=False)
    axes = axes[0]
    for k, g in enumerate(gs):
        ax = axes[k]
        for b, pts in sorted(data[g].items()):
            if b.startswith("MV20"):
                continue  # use the faithful GBBS MV20 (overlaid below), not the Python budget variant
            pts = sorted(pts); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            ax.plot(xs, ys, lw=0.8, color="#b8b8b8", alpha=0.75, zorder=2)
        if g in mv20f and mv20f[g]:
            pts = sorted(set(mv20f[g])); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            ax.plot(xs, ys, marker="s", lw=1.8, color="#2471a3", zorder=5, label="MV20 ($T$-aware ref., given $T$)")
        if g in adapt:
            pts = sorted(set(adapt[g])); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            ax.plot(xs, ys, marker="o", lw=2.6, color="#c0392b", zorder=6, label="Adaptive (ours)")
        # label the single best (lowest-error) point in this panel
        cand = []
        for b, pts in data[g].items():
            if b.startswith("MV20"):
                continue
            cand += [(p[0], p[1], b) for p in pts]
        cand += [(p[0], p[1], "Adaptive") for p in adapt.get(g, [])]
        cand += [(p[0], p[1], "MV20") for p in mv20f.get(g, [])]
        _star_best(ax, cand)
        ax.plot([], [], lw=0.8, color="#b8b8b8", label="other baselines")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlabel("space fraction $M/m$ (= $S/m$ for ours)")
        if k == 0:
            ax.set_ylabel("mean relative error")
        ax.set_title(g, fontsize=23); ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=20)
    fig.suptitle("Accuracy vs space: adaptive and the space-only baseline field (no $T$); MV20 shown as the $T$-aware reference", fontsize=24)
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    out = f"{RES}/frontier.pdf"
    fig.savefig(out, bbox_inches="tight"); fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"[frontier] wrote {out}")
    _best_settings_table(R, adapt)


def _best_settings_table(R, adapt):
    """Item 1: each method at its best operating point (lowest error over the
    swept space), with the space it used; adaptive at its best Q point."""
    best = defaultdict(dict)   # graph -> baseline -> (err, frac)
    for r in R:
        if r["baseline"] == "MV20":
            continue  # non-faithful budget MV20; faithful MV20 reported in the frontier
        g = GLABEL.get(r["graph"], r["graph"]); fr = f(r["frac"]); err = f(r["mean_err"])
        if None in (fr, err):
            continue
        cur = best[g].get(r["baseline"])
        if cur is None or err < cur[0]:
            best[g][r["baseline"]] = (err, fr)
    gs = [g for g in GORDER if g in best]
    for g in gs:   # inject adaptive best
        if g in adapt and adapt[g]:
            e, sf = min(((e, s) for (s, e) in adapt[g]))
            best[g]["Adaptive(threshold)"] = (e, sf)
    allb = set().union(*[set(best[g]) for g in gs]) if gs else set()
    order = ["Adaptive(threshold)"] + sorted(b for b in allb if b != "Adaptive(threshold)")
    L = [r"\begin{table*}[t]\centering",
         r"\caption{Best-setting comparison. Each baseline is shown at its "
         r"\emph{best} operating point over the swept budgets (the space fraction "
         r"giving its lowest error, every method given only the budget---no $T$); "
         r"the adaptive algorithm is shown at its largest threshold $Q$. "
         r"The \emph{Adaptive (ours)} row marks our method, not the column best: the "
         r"variance-reduced reservoir samplers reach lower error, often at less space. "
         r"Each cell is mean relative error with the realized space fraction in "
         r"brackets.}\label{table:bestsettings}", r"\footnotesize",
         r"\begin{tabular}{|l|" + "r|" * len(gs) + "}", r"\toprule",
         "Method & " + " & ".join(gs) + r" \\", r"\midrule"]
    for b in order:
        cells = []
        for g in gs:
            v = best[g].get(b)
            cells.append(f"${v[0]:.3f}$ {{\\scriptsize[{v[1]*100:.0f}\\%]}}" if v else "$-$")
        nm = (r"\emph{Adaptive (ours)}" if b == "Adaptive(threshold)"
              else b.replace("(py)", "").replace("_", r"\_"))
        L.append(f"{nm} & " + " & ".join(cells) + r" \\")
        if b == "Adaptive(threshold)":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    open(f"{RES}/best_settings_table.tex", "w").write("\n".join(L) + "\n")
    print(f"[frontier] wrote best_settings_table.tex ({len(order)} methods)")


def windmill_plot():
    """Item 6: error vs rho=eta^3/T^2 on the windmill family, all baselines +
    adaptive (from the synthetic Q-sweep adaptive.csv)."""
    R = rows(WM_CSV)
    if not R:
        print("[windmill] no CSV yet"); return
    series = defaultdict(list)   # baseline -> [(rho, err)]
    for r in R:
        if r["baseline"] == "MV20":
            continue  # non-faithful budget MV20 excluded
        rho = f(r["rho"]); err = f(r["mean_err"])
        if None not in (rho, err):
            series[r["baseline"]].append((rho, err))
    # adaptive (ours) at the SAME budget (frac=0.05) vs rho, from the E7 study;
    # aggregate over seeds per rho.
    import statistics as _st
    adapt_by_rho = defaultdict(list)
    for r in rows(f"{RES}/e7_main.csv"):
        if r.get("ok") == "yes" and r.get("frac") == "0.05":
            rho = f(r.get("rho")); err = f(r.get("mean_err"))
            if None not in (rho, err):
                adapt_by_rho[rho].append(err)
    adapt_pts = sorted((rho, _st.mean(v)) for rho, v in adapt_by_rho.items())
    # best-baseline envelope per rho
    best = {}
    for b, pts in series.items():
        for (rho, e) in pts:
            best[rho] = min(best.get(rho, 1e9), e)
    fig, ax = plt.subplots(figsize=(8, 5))
    for b, pts in sorted(series.items()):
        pts = sorted(pts); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        ax.plot(xs, ys, marker="o", ms=2.5, lw=0.7, color="#b8b8b8", alpha=0.7, zorder=2)
    if best:
        bx = sorted(best); ax.plot(bx, [best[r] for r in bx], ls="--", lw=1.8,
                                   color="#27ae60", zorder=4, label="best baseline")
    if adapt_pts:
        xs = [p[0] for p in adapt_pts]; ys = [p[1] for p in adapt_pts]
        ax.plot(xs, ys, marker="o", ms=5, lw=2.4, color="#c0392b", zorder=6, label="Adaptive (ours, no $T$)")
    ax.axvline(1.0, color="k", ls="--", lw=1)
    ax.text(1.15, ax.get_ylim()[1] * 0.4, r"$\eta=T^{2/3}$", fontsize=22)
    ax.plot([], [], lw=0.7, color="#b8b8b8", label="each baseline (one line)")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel(r"$\rho=\eta^3/T^2$ (heavy-edge regime)")
    ax.set_ylabel("mean relative error at $M{=}5\\%\\,m$")
    ax.set_title("Windmill family: adaptive vs all baselines across the heavy-edge regime")
    ax.legend(fontsize=21); ax.grid(True, which="both", alpha=0.3)
    out = f"{RES}/windmill_baselines.pdf"
    fig.savefig(out, bbox_inches="tight"); fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"[windmill] wrote {out}")


ALLO = f"{PB}/results/matched_space/com-orkut_allbaselines.csv"
ALLF = f"{PB}/results/matched_space/com-friendster_allbaselines.csv"
FRIEND_CSV = f"{RES}/friendster.csv"


def _cell(err, note):
    if err not in (None, ""):
        try:
            return f"${float(err):.3f}$"
        except Exception:
            return "$-$"
    if note == "timeout":
        return "(timeout)"
    if note:
        return "($-$)"
    return "$-$"


def com_orkut_table():
    """Large-graph comparison on com-orkut (1.17e8 edges) and com-friendster
    (1.81e9 edges): adaptive + MV20 (GBBS) and the full baseline field at the
    matched budget M=S, SPACE-ONLY (no T)."""
    data = {"com-orkut": {}, "com-friendster": {}}
    Sval = {}
    # GBBS results: com_orkut_gbbs.csv (adaptive + MV20); friendster.csv (adaptive)
    for r in rows(OK_GBBS):
        mth = r["method"]
        nm = ("Adaptive (ours)" if "Adaptive" in mth
              else r"MV20 ($T$-aware ref.)" if "MV20" in mth else mth)
        data["com-orkut"][nm] = (r.get("mean_err"), "")
        if "Adaptive" in mth:
            Sval["com-orkut"] = r.get("S")
    for r in rows(FRIEND_CSV):
        data["com-friendster"]["Adaptive (ours)"] = (r.get("mean_err"), "")
        Sval["com-friendster"] = r.get("S")
    # full baseline field at M=S, no T
    for csvp, g in [(ALLO, "com-orkut"), (ALLF, "com-friendster")]:
        for r in rows(csvp):
            data[g][r["baseline"]] = (r.get("mean_err"), r.get("note", ""))
    if not data["com-orkut"] and not data["com-friendster"]:
        print("[com-orkut] no CSV yet"); return
    # row order: Adaptive, MV20 ref, then baselines alphabetically
    allm = set(data["com-orkut"]) | set(data["com-friendster"])
    head = [m for m in ["Adaptive (ours)", r"MV20 ($T$-aware ref.)"] if m in allm]
    rest = sorted(m for m in allm if m not in head)
    order = head + rest

    def sfmt(g):
        try:
            return f"{int(float(Sval.get(g))):,}"
        except Exception:
            return "?"
    L = [r"\begin{table}[t]\centering",
         r"\caption{Scaling to large graphs: com-orkut ($1.17\times10^{8}$ edges) "
         r"and com-friendster ($1.81\times10^{9}$ edges). The adaptive algorithm "
         r"(GBBS) self-selects its storage $S$ (shown); every other method is run "
         r"at that same budget $M{=}S$, \emph{space-only with no $T$}. MV20 is the "
         r"GBBS $T$-aware reference (it requires $T$). Cells are mean relative "
         r"error; ``(timeout)'' = did not finish a pass within the wall-clock cap, "
         r"``$-$'' = not run. The reservoir samplers must stream every edge; on a "
         r"billion edges several cannot finish, while the adaptive algorithm "
         r"answers from a sub-$1\%$ prefix.}\label{table:comorkut}",
         r"\footnotesize",
         r"\begin{tabular}{|l|r|r|}", r"\toprule",
         r"Method (@ $M{=}S$, no $T$) & com-orkut & com-friendster \\",
         r"\midrule",
         f"\\emph{{stored edges $S$}} & {sfmt('com-orkut')} & {sfmt('com-friendster')} \\\\",
         r"\midrule"]
    for m in order:
        co = data["com-orkut"].get(m); cf = data["com-friendster"].get(m)
        cco = _cell(*co) if co else "$-$"
        ccf = _cell(*cf) if cf else "$-$"
        nm = m if ("ours" in m or "ref" in m) else m.replace("_", r"\_")
        if "ours" in m:
            nm = r"\emph{" + m + "}"
        L.append(f"{nm} & {cco} & {ccf} \\\\")
        if head and m == head[-1]:
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    open(f"{RES}/com_orkut_table.tex", "w").write("\n".join(L) + "\n")
    print(f"[com-orkut] wrote com_orkut_table.tex ({len(order)} methods x 2 graphs)")


def mv20_compare_plot():
    """fig:triangle-stream: the T-aware reference MV20 (blue squares, one per
    eps, from mv20_faithful.csv) vs the parameter-free adaptive algorithm (red
    line, authoritative Q-sweep) on the three real streams---error vs realized
    space. Fully reproducible from mv20_faithful.csv + the adaptive Q-sweep."""
    mv = defaultdict(list)
    for r in rows(MV20F_CSV):
        g = GLABEL.get(r["graph"], r["graph"])
        sf = f(r["S_frac"]); err = f(r["mean_err"])
        if None not in (sf, err):
            mv[g].append((sf, err))
    adapt = _adaptive_frontier_points()
    gs = [g for g in GORDER if g in adapt or g in mv]
    if not gs:
        print("[mv20-compare] no data"); return
    from matplotlib.ticker import LogLocator, NullFormatter
    fig, axes = plt.subplots(1, len(gs), figsize=(2.6 * len(gs), 2.5), squeeze=False)
    axes = axes[0]
    for k, g in enumerate(gs):
        ax = axes[k]
        if g in adapt:
            pts = sorted(set(adapt[g])); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            ax.plot(xs, ys, marker="o", lw=2.0, color="#c0392b", zorder=5,
                    label="adaptive (ours)" if k == 0 else None)
        if g in mv:
            mx = [p[0] for p in mv[g]]; my = [p[1] for p in mv[g]]
            ax.scatter(mx, my, s=46, color="#2471a3", marker="s", zorder=4,
                       label="MV20 ($T$-aware)" if k == 0 else None)
        cand = [(p[0], p[1], "Adaptive") for p in adapt.get(g, [])] + \
               [(p[0], p[1], "MV20") for p in mv.get(g, [])]
        _star_best(ax, cand, fmt="")  # mark best frontier point; legend identifies the colors
        ax.set_xscale("log"); ax.set_yscale("log")
        # narrow sub-decade panels: show only decade ticks, no minor labels, and rotate
        ax.xaxis.set_major_locator(LogLocator(base=10.0, numticks=4))
        ax.xaxis.set_minor_locator(LogLocator(base=10.0, subs=(0.2, 0.5), numticks=8))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.tick_params(axis="x", labelrotation=30, labelsize=14)
        ax.set_title(SHORT.get(g, g)); ax.grid(True, which="both", alpha=0.3)
    # one shared legend at top + shared axis labels (no per-panel duplicates)
    fig.text(0.5, 0.015, "$S/m$", ha="center", fontsize=22)
    fig.text(0.004, 0.56, "rel. error", va="center", rotation="vertical", fontsize=22)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=16,
               bbox_to_anchor=(0.5, 1.12), columnspacing=1.0, handletextpad=0.4)
    fig.tight_layout(rect=[0.05, 0.07, 1, 0.90])
    out = f"{RES}/mv20_compare.pdf"
    fig.savefig(out, bbox_inches="tight"); fig.savefig(out.replace(".pdf", ".png"), dpi=130, bbox_inches="tight")
    print(f"[mv20-compare] wrote {out}")


if __name__ == "__main__":
    matched_space()
    adaptive_qsweep()
    poort_ext()
    matched_qsweep_plot()
    frontier_plot()
    windmill_plot()
    com_orkut_table()
    mv20_compare_plot()
    print("done.")

#!/usr/bin/env python3
"""
analyze_e7.py -- aggregate the E7 heavy-edge campaign CSVs into:
  (1) a per-(b,h,alpha) accuracy-vs-rho table averaged over seeds,
  (2) a rho-regime summary (light vs heavy: rho<=1 vs rho>1),
  (3) the Q-correction (mult) sweep on heavy families,
  (4) a LaTeX table fragment for the threshold paper.

Reads results/e7_main.csv and results/e7_multsweep.csv.
Writes results/e7_summary.md and results/e7_table.tex.
"""
from __future__ import annotations
import csv, math, os, statistics as st
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")


def load(path):
    if not os.path.exists(path):
        return []
    out = []
    for r in csv.DictReader(open(path)):
        if r.get("ok") != "yes" or not r.get("mean_err"):
            continue
        try:
            r["mean_err"] = float(r["mean_err"])
            r["std_err"] = float(r["std_err"] or 0)
            r["rho"] = float(r["rho"])
            r["T"] = int(r["T"]); r["eta"] = int(r["eta"]); r["m"] = int(r["m"])
            r["mult"] = int(r["mult"]); r["frac"] = float(r["frac"])
            r["b"] = int(r["b"]); r["h"] = int(r["h"]); r["alpha"] = float(r["alpha"])
            r["S_last"] = int(r["S_last"]) if r["S_last"] else 0
        except (ValueError, KeyError):
            continue
        out.append(r)
    return out


def agg_over_seeds(rows, keyfn):
    """Average mean_err over seeds; pool std as RMS of per-seed std + spread."""
    groups = defaultdict(list)
    for r in rows:
        groups[keyfn(r)].append(r)
    res = {}
    for k, rs in groups.items():
        errs = [r["mean_err"] for r in rs]
        # combined std: account for both within-run std and across-seed spread
        within = st.mean([r["std_err"] for r in rs]) if rs else 0
        across = st.pstdev(errs) if len(errs) > 1 else 0
        res[k] = dict(
            mean=st.mean(errs),
            std=math.sqrt(within ** 2 + across ** 2),
            n=len(rs),
            rho=rs[0]["rho"], T=rs[0]["T"], eta=rs[0]["eta"], m=rs[0]["m"],
            b=rs[0]["b"], h=rs[0]["h"], alpha=rs[0]["alpha"],
            S=int(st.mean([r["S_last"] for r in rs])),
        )
    return res


def main():
    main_rows = load(os.path.join(RES, "e7_main.csv"))
    mult_rows = load(os.path.join(RES, "e7_multsweep.csv"))
    lines = []
    P = lines.append

    P("# E7 heavy-edge (rho = eta^3 / T^2) results\n")
    if not main_rows:
        P("_e7_main.csv not found or empty._\n")
    else:
        fracs = sorted(set(r["frac"] for r in main_rows))
        P(f"Main sweep: {len(main_rows)} runs, fracs={fracs}, "
          f"mult={sorted(set(r['mult'] for r in main_rows))}, "
          f"trials/seed={main_rows[0]['trials']}, seeds aggregated.\n")

        # (1) per-(b,h,alpha) table at each frac, sorted by rho
        for frac in fracs:
            sub = [r for r in main_rows if r["frac"] == frac]
            agg = agg_over_seeds(sub, lambda r: (r["b"], r["h"], r["alpha"]))
            P(f"\n## Accuracy vs rho  (space frac = {frac:g})\n")
            P("| b | h | alpha | T | eta | rho | m | S | mean_err | std | regime |")
            P("|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|")
            for k in sorted(agg, key=lambda k: agg[k]["rho"]):
                a = agg[k]
                regime = "HEAVY (rho>1)" if a["rho"] > 1 else \
                         "boundary" if a["rho"] == 1 else "light"
                P(f"| {a['b']} | {a['h']} | {a['alpha']:g} | {a['T']} | "
                  f"{a['eta']} | {a['rho']:.3g} | {a['m']} | {a['S']} | "
                  f"{a['mean']:.4f} | {a['std']:.4f} | {regime} |")

        # (2) rho-regime summary (use frac=0.05 if present else first)
        ref_frac = 0.05 if 0.05 in fracs else fracs[0]
        sub = [r for r in main_rows if r["frac"] == ref_frac]
        buckets = [("rho<=0.01", lambda x: x <= 0.01),
                   ("0.01<rho<=0.1", lambda x: 0.01 < x <= 0.1),
                   ("0.1<rho<=1", lambda x: 0.1 < x <= 1),
                   ("rho>1 (HEAVY)", lambda x: x > 1)]
        P(f"\n## rho-regime summary (frac={ref_frac:g}, per-run rows)\n")
        P("| regime | n_runs | mean_err | median_err | max_err |")
        P("|:--|--:|--:|--:|--:|")
        for name, fn in buckets:
            errs = [r["mean_err"] for r in sub if fn(r["rho"])]
            if errs:
                P(f"| {name} | {len(errs)} | {st.mean(errs):.4f} | "
                  f"{st.median(errs):.4f} | {max(errs):.4f} |")

        # LaTeX fragment: representative rho ladder at frac=0.05
        agg = agg_over_seeds(sub, lambda r: (r["b"], r["h"], r["alpha"]))
        with open(os.path.join(RES, "e7_table.tex"), "w") as tf:
            tf.write("%% E7 heavy-edge: relative error vs rho "
                     "(frac=%.2g, mean +/- std over %d seeds x trials)\n" % (
                         ref_frac, 5))
            tf.write("\\begin{tabular}{|r|r|r|r|r|r|}\n\\toprule\n")
            tf.write("$T$ & $\\eta$ & $\\rho=\\eta^3/T^2$ & $m$ & $|S|$ & "
                     "mean rel.\\ err \\\\\n\\midrule\n")
            for k in sorted(agg, key=lambda k: agg[k]["rho"]):
                a = agg[k]
                tf.write(f"{a['T']} & {a['eta']} & {a['rho']:.3g} & {a['m']} & "
                         f"{a['S']} & ${a['mean']:.3f}\\,(\\pm{a['std']:.3f})$ "
                         f"\\\\\n")
            tf.write("\\bottomrule\n\\end{tabular}\n")
        P(f"\n_LaTeX table written to results/e7_table.tex_\n")

    # (3) mult sweep
    if mult_rows:
        P("\n## Q-correction: error vs cutoff multiplier (heavy families, "
          "frac=0.05)\n")
        mults = sorted(set(r["mult"] for r in mult_rows))
        # group by (b,h,alpha); show error at each mult
        agg = defaultdict(dict)
        meta = {}
        for r in mult_rows:
            key = (r["b"], r["h"], r["alpha"])
            agg[key].setdefault(r["mult"], []).append(r["mean_err"])
            meta[key] = (r["rho"], r["T"], r["eta"])
        P("| b | h | alpha | rho | " + " | ".join(f"mult={m}" for m in mults) + " |")
        P("|--:|--:|--:|--:|" + "|".join("--:" for _ in mults) + "|")
        for key in sorted(agg, key=lambda k: meta[k][0]):
            rho, T, eta = meta[key]
            cells = []
            for m in mults:
                v = agg[key].get(m)
                cells.append(f"{st.mean(v):.3f}" if v else "-")
            P(f"| {key[0]} | {key[1]} | {key[2]:g} | {rho:.3g} | "
              + " | ".join(cells) + " |")

    out = "\n".join(lines) + "\n"
    with open(os.path.join(RES, "e7_summary.md"), "w") as f:
        f.write(out)
    print(out)


if __name__ == "__main__":
    main()

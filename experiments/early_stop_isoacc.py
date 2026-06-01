#!/usr/bin/env python3
"""
Two experiments that contrast the threshold algorithm's EARLY STOPPING
against the methods that must be handed a space budget and must consume
the whole stream:

(E) Iso-accuracy minimum space. Target = the best accuracy the adaptive
    algorithm reaches (largest Q). For every baseline, the smallest
    stored-edge budget (space fraction) at which it MATCHES that accuracy,
    read off its accuracy-vs-space frontier. -> table:isoacc

(H) Early stopping / stream consumed. The adaptive algorithm halts after
    its self-selected prefix of S edges; every reservoir/sampling method
    must ingest all m edges to finalize its sample. We report the
    fraction of the stream each consumes before it can answer, and the
    resulting stream-read reduction m/S. -> table:earlystop
"""
import csv, os
from collections import defaultdict

E7 = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/RandomOrder/e7_heavy_edge/results"
MS = "/nfs/roberts/scratch/pi_ql324/ql324/triangle_counting/learning-triangles/PrefixBucket/results/matched_space"
GLAB = {"superuser": "sx-superuser", "wiki": "wiki-talk", "hepph": "cit-HepPh"}
GORDER = ["sx-superuser", "wiki-talk", "cit-HepPh"]


def rows(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def adaptive_best():
    """per graph: (best_err, S_frac, m) at the largest Q in the real Q-sweep."""
    best = {}
    for r in rows(f"{E7}/adaptive_real.csv"):
        g = GLAB.get(r["graph"], r["graph"]); err = f(r["mean_err"]); sf = f(r["S_frac"]); m = f(r["m"])
        if None in (err, sf):
            continue
        if g not in best or err < best[g][0]:
            best[g] = (err, sf, m)
    return best


def frontier_rows():
    return rows(f"{MS}/frontier.csv") + rows(f"{MS}/frontier_hepph.csv")


def iso_accuracy_table():
    best = adaptive_best()
    # baseline -> graph -> sorted [(frac, err)]
    fr = defaultdict(lambda: defaultdict(list))
    for r in frontier_rows():
        if r["baseline"] == "MV20":
            continue
        g = GLAB.get(r["graph"], r["graph"]); fr_ = f(r["frac"]); err = f(r["mean_err"])
        if None not in (fr_, err):
            fr[r["baseline"]][g].append((fr_, err))
    gs = [g for g in GORDER if g in best]
    baselines = sorted(fr)
    L = [r"\begin{table*}[t]\centering",
         r"\caption{Iso-accuracy minimum space. Target accuracy (top row) is the "
         r"best mean relative error the threshold algorithm reaches (largest $Q$), "
         r"at the realized space shown. For each baseline we report the smallest "
         r"space fraction at which its accuracy-vs-space frontier first meets that "
         r"target ($>\!20\%$ = not reached within the swept range). The "
         r"variance-reduced reservoir samplers match our accuracy at \emph{less} "
         r"stored space---but only by consuming the \emph{entire} stream "
         r"(Table~\ref{table:earlystop}), whereas we read a short prefix.}"
         r"\label{table:isoacc}", r"\footnotesize",
         r"\begin{tabular}{|l|" + "r|" * len(gs) + "}", r"\toprule",
         "Method & " + " & ".join(gs) + r" \\", r"\midrule",
         "\\emph{Adaptive (ours) target} & " +
         " & ".join(f"${best[g][0]:.3f}$ @ {best[g][1]*100:.0f}\\%" for g in gs) + r" \\",
         r"\midrule"]
    for b in baselines:
        cells = []
        for g in gs:
            target = best[g][0]
            pts = sorted(fr[b].get(g, []))
            hit = next((fr_ for (fr_, err) in pts if err <= target * 1.05), None)
            cells.append(f"{hit*100:.0f}\\%" if hit is not None else "$>$20\\%")
        L.append(f"{b.replace('_', chr(92)+'_')} & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    open(f"{E7}/isoacc_table.tex", "w").write("\n".join(L) + "\n")
    print("[iso-acc] wrote isoacc_table.tex")


def early_stop_table():
    # Use the matched operating point (moderate Q featured in table:matched),
    # i.e. the S at which the algorithm gives its single-digit estimate -- read
    # from matched_space.csv -- not the largest-Q best-accuracy point.
    matched = {}
    for r in rows(f"{MS}/matched_space.csv"):
        g = GLAB.get(r["graph"], r["graph"]); S = f(r["S"])
        if S:
            matched[g] = S
    mof = {}
    for r in rows(f"{E7}/adaptive_real.csv"):
        g = GLAB.get(r["graph"], r["graph"]); mof[g] = f(r["m"])
    # adaptive S (edges read) at its best operating point = S_frac * m
    L = [r"\begin{table}[t]\centering",
         r"\caption{Early stopping: stream consumed before an estimate is "
         r"available. The threshold algorithm halts after its self-selected "
         r"prefix of $S$ edges; every reservoir/sampling baseline is single-pass "
         r"but must ingest all $m$ edges to finalize its sample. At the matched "
         r"operating point of Table~\ref{table:matched}, we report the edges the "
         r"threshold algorithm reads and the resulting stream-read reduction $m/S$ "
         r"over any whole-stream method. The reduction grows with stream length: on "
         r"the billion-edge com-friendster the algorithm answers after $0.46\%$ of "
         r"the stream, a $215\times$ reduction.}"
         r"\label{table:earlystop}", r"\footnotesize",
         r"\begin{tabular}{|l|r|r|r|r|}", r"\toprule",
         r"Stream & $m$ & adaptive reads $S$ & $S/m$ & reduction $m/S$ \\",
         r"\midrule"]
    rowdata = []
    for g in GORDER:
        if g in matched and mof.get(g):
            m = mof[g]; S = matched[g]
            rowdata.append((g, m, S, S / m))
    # com-orkut from GBBS table
    for r in rows(f"{MS}/com_orkut_gbbs.csv"):
        if r["method"].startswith("Adaptive"):
            S = f(r["S"]); m = 117185083.0
            rowdata.append(("com-orkut", m, S, S / m))
    # com-friendster (billion-edge)
    for r in rows(f"{E7}/friendster.csv"):
        S = f(r["S"]); m = f(r["m"])
        if None not in (S, m):
            rowdata.append(("com-friendster", m, S, S / m))
    for (g, m, S, sf) in rowdata:
        L.append(f"{g} & {int(m):,} & {int(S):,} & {sf*100:.1f}\\% & ${m/S:.0f}\\times$ \\\\")
    L += [r"\midrule",
          r"\emph{any reservoir/sampling method} & $m$ & $m$ & $100\%$ & $1\times$ \\",
          r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    open(f"{E7}/earlystop_table.tex", "w").write("\n".join(L) + "\n")
    print("[early-stop] wrote earlystop_table.tex")


if __name__ == "__main__":
    iso_accuracy_table()
    early_stop_table()
    print("done.")

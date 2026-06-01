# Threshold Streaming Triangle Counting — Code & Reproducibility

Supplementary material for the VLDB (Scalable Data Science) submission on the
**threshold (adaptive) streaming triangle-counting algorithm**.

The threshold algorithm is a parameter-free, *early-stopping* streaming
estimator for the number of triangles `T` in a graph. Given only a triangle
threshold `Q` (no target `T`, no memory budget), it reads a uniformly
random-order edge stream until the observed prefix contains `Q` triangles,
**stops** after `S` edges, and returns the extrapolated estimate

```
  T_hat = Q * (m / S)^3 .
```

Because a random `f`-fraction prefix contains about `f^3 T` triangles, the rule
self-selects `S/m ≈ (Q/T)^{1/3}`: it reads only a 1–9 % prefix on real streams,
yet returns a whole-graph estimate with single-digit relative error — without
ever knowing `T` and without a full pass over the stream. This repository
contains the algorithm, all baselines, the experiment harness, the result data,
and the plotting code needed to reproduce the paper's figures and tables.

---

## 1. Repository layout

```
threshold-triangle-counting/
├── README.md                 ← this file
├── build.sh                  ← builds the three C++ binaries (no git needed)
├── requirements.txt          ← Python deps (numpy, matplotlib)
│
├── algorithm/gbbs/           ← C++ implementation, vendored on the GBBS framework
│   └── benchmarks/
│       ├── StreamingTriangles/        ← OUR threshold/adaptive algorithm
│       │     StreamingTriangle.h/.cc
│       ├── McGregorVorotnikova20/      ← OUR MV20 baseline (state-of-the-art)
│       │     StreamingTriangle.h/.cc, sparse_set.h
│       └── TriangleCounting/ShunTangwongsan15/  ← exact counter (ground truth)
│
├── baselines/                ← 25+ streaming/sampling baselines (Python)
│   ├── streaming_baselines.py        (TRIÈST, ThinkD, WRS, GREAT, MASCOT, …)
│   └── streaming_baselines_extra.py  (MV20, MVV16, Doulion, sparsifier, wedge, …)
│
├── experiments/              ← experiment drivers + SLURM scripts
│   ├── matched_space.py, graph_experiments.py, fair_early_stop.py,
│   │   reservoir_stop_early.py, com_orkut_baselines.py, run_adaptive.py,
│   │   run_real.py, run_order.py, run_e7.py, early_stop_isoacc.py, …
│   └── slurm/                        ← the exact sbatch scripts used on our cluster
│
├── plotting/                 ← regenerate every figure/table from the CSVs
│   ├── plot_compare.py        → adaptive_qsweep.pdf, mv20_compare.pdf, tables
│   ├── plot_earlystop_fair.py → earlystop_fair.pdf
│   └── plot_e4.py             → e4_scaling.pdf
│
├── data/                     ← shipped graphs + download/reconstruct instructions
│   ├── reddit, copresence, hepph     (small/medium real graphs, ready to use)
│   ├── README.md                     (sources + commands for the large graphs)
│   └── reconstruct/preprocess.py     (raw download → paper edge-stream format)
│
├── results/                  ← result CSVs (regenerate figures without re-running)
│   ├── PrefixBucket/results/matched_space/*.csv
│   └── e7_heavy_edge/results/*.csv
│
└── figures/                  ← the four figure PDFs as they appear in the paper
```

`algorithm/gbbs/` is our fork of **GBBS** (Graph Based Benchmark Suite,
Dhulipala–Blelloch–Shun). Only `benchmarks/StreamingTriangles/` and
`benchmarks/McGregorVorotnikova20/` are our contribution; the surrounding
framework (`gbbs/`, `parlaylib`, etc.) is upstream and retained so the code
builds out of the box. See **§8 Provenance**.

---

## 2. Requirements

* **C++**: a C++17 compiler (`g++ ≥ 7`; tested with `g++ 8.5.0`), `make`.
  Parallelism uses ParlayLib (bundled); no external libraries are required
  (`jemalloc` is used if present but is optional).
* **Python**: Python 3.8+ with `numpy` (baselines/harness) and `matplotlib`
  (plotting). `pip install -r requirements.txt`.
* No GPU, no network access required for the shipped graphs.

---

## 3. Quick start

### (a) Regenerate the paper figures from shipped data — ~1 minute

No compilation or experiments needed; uses only the CSVs in `results/`.

```bash
pip install -r requirements.txt
cd plotting
python3 plot_e4.py              # -> e4_scaling.pdf      (strong scaling)
python3 plot_earlystop_fair.py  # -> earlystop_fair.pdf  (early stopping)
python3 plot_compare.py         # -> adaptive_qsweep.pdf, mv20_compare.pdf + LaTeX tables
```

Outputs are written under `results/e7_heavy_edge/results/`. Compare them to the
reference PDFs in `figures/`. (Paths resolve relative to the repo; override the
root with the `THRESHOLD_REPO` environment variable if you move things.)

### (b) Build and run the threshold algorithm on a shipped graph

```bash
./build.sh                      # builds threshold, MV20, and the exact counter

BIN=algorithm/gbbs/benchmarks/StreamingTriangles/StreamingTriangle
EMPTY=algorithm/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h
$BIN -i data/reddit -mult 10 -minimum_sample 1 -rand -rand_trial \
     -trials 3 -rounds 1 -s $EMPTY
```

Expected output (per trial): the self-selected prefix `S`, the estimate, the
exact count, and the relative error — e.g. on `reddit`,
`### Exact Triangle Count: 406391` with `### Error: ~0.05` after reading
`S ≈ 8 000–16 000` of `m = 124 330` edges.

### (c) Reproduce experiments from scratch

See **§6**. This rebuilds the raw CSVs in `results/` (needs the datasets and,
for the billion-edge graphs, a large-memory machine).

---

## 4. Building the C++ binaries

```bash
./build.sh                      # uses g++; or:  CC=clang++ ./build.sh
```

`build.sh` builds three binaries:

| Binary | Path | Role |
|---|---|---|
| threshold (adaptive) | `…/StreamingTriangles/StreamingTriangle` | our algorithm |
| MV20 | `…/McGregorVorotnikova20/StreamingTriangle` | state-of-the-art baseline |
| exact counter | `…/TriangleCounting/ShunTangwongsan15/Triangle` | ground truth |

> **Note.** The GBBS makefiles normally locate their root via `git rev-parse`.
> Since this snapshot ships without a `.git`, `build.sh` passes an absolute
> `ROOTDIR` instead (`make ROOTDIR="$PWD/algorithm/gbbs/" CC=g++`). No git
> checkout is needed.

---

## 5. Running the algorithms (CLI reference)

Both streaming binaries read the edge stream with `-i <file>` and take a
(placeholder) static graph with `-s <file>`; use the bundled empty graph
`algorithm/gbbs/benchmarks/EdgeOrientation/ParallelLDS/empty_h`.

**Threshold / adaptive** (`StreamingTriangles/StreamingTriangle`):

| Flag | Meaning |
|---|---|
| `-mult <k>` | sets the triangle threshold `Q = k·⌈log₂ m⌉` (the *only* knob) |
| `-minimum_sample <S0>` | minimum prefix before the stopping rule is checked |
| `-rand` / `-rand_trial` | read the stream in a uniformly random order (re-shuffled per trial) |
| `-trials <t>` / `-rounds <r>` | repetitions for mean/variance |
| `-keep_order` | disable shuffling (natural/file-order run) |
| `-no_ground_truth` | skip the exact count (timing-only runs) |
| `-seed <s>` | RNG seed for reproducibility |

**MV20** (`McGregorVorotnikova20/StreamingTriangle`): `-eps <ε>` (error
parameter; MV20 is given the true `T`), `-trials`, `-t_estimate` (ablation:
feed a deliberately wrong `T`).

**Exact** (`TriangleCounting/ShunTangwongsan15/Triangle`): `-s <graph>`.

Set the worker count with `PARLAY_NUM_THREADS=<n>` (the strong-scaling
experiment sweeps this 1→64).

---

## 6. Reproducing the experiments

The raw CSVs in `results/` are produced by the drivers in `experiments/`
(which call the C++ binaries and the Python baselines). The Python baselines
live in `baselines/` and share one interface: `algo(edges, M, rng, ctx=None) →
estimate`.

| Experiment | Driver | Produces |
|---|---|---|
| Matched-space comparison (all baselines at `M=S`, no `T`) | `matched_space.py` | `matched_space.csv` |
| Per-graph: matched / stream-read / natural-order | `graph_experiments.py` | `*_matched.csv`, `*_streamread.csv`, `*_natord.csv` |
| Fair forced-early-stop (all baselines stop at prefix `S`) | `fair_early_stop.py` | `fair_early_stop.csv` |
| Billion-edge reservoir early-stop | `reservoir_stop_early.py` | `{orkut,friendster}_stopearly.csv` |
| Adaptive `Q`-sweep on real graphs | `run_adaptive.py`, `run_real.py` | `adaptive_real.csv` |
| Order robustness (natural / adversarial / random) | `run_order.py` | order CSVs |
| Iso-accuracy / early-stop tables | `early_stop_isoacc.py` | `isoacc_table.tex`, `earlystop_table` |
| Large graphs (com-orkut, com-friendster) | `slurm/com_orkut.sbatch`, `slurm/friendster.sbatch` | `com_orkut_gbbs.csv`, `friendster.csv`, … |

Example (small graph, no cluster needed):

```bash
cd experiments
python3 fair_early_stop.py          # copresence, reddit, hepph, … at identical prefix S
```

> **Heads-up on paths.** The experiment drivers and the `slurm/*.sbatch` scripts
> contain absolute paths and SLURM directives from our cluster (partition,
> account, the `GRAPHS` dict in `matched_space.py` with each graph's edge-file
> path and exact `T`). They are included for full transparency and are easy to
> retarget: edit the path constants near the top of each script and point them
> at your local `data/` files. The **plotting** scripts (§3a) are already
> path-portable and are the quickest way to verify the published numbers.

---

## 7. Mapping: paper artifact → generator → input data

| Paper artifact | Generated by | Key input CSV(s) |
|---|---|---|
| Fig. — adaptive `Q`-sweep (`adaptive_qsweep.pdf`) | `plotting/plot_compare.py` | `e7…/adaptive_real.csv`, `adaptive_verify.csv` |
| Fig. — vs. MV20 (`mv20_compare.pdf`) | `plotting/plot_compare.py` | `e7…/mv20_faithful.csv`, `adaptive_real.csv` |
| Fig. — early stopping (`earlystop_fair.pdf`) | `plotting/plot_earlystop_fair.py` | `matched_space/fair_early_stop.csv`, `*_stopearly.csv` |
| Fig. — strong scaling (`e4_scaling.pdf`) | `plotting/plot_e4.py` | `e7…/e4_threads.csv` |
| Table — matched space | `plotting/plot_compare.py` | `matched_space/matched_space.csv` |
| Table — large graphs | `plotting/plot_compare.py` | `com_orkut*.csv`, `com-friendster*.csv` |
| Tables — iso-accuracy / early-stop | `experiments/early_stop_isoacc.py` | matched-space + adaptive CSVs |

---

## 8. Provenance and attribution

* **GBBS** (`algorithm/gbbs/`): Graph Based Benchmark Suite — Dhulipala,
  Blelloch, Shun. Vendored as the build substrate; see `algorithm/gbbs/LICENSE`
  and https://github.com/ParAlg/gbbs. **Our additions** are
  `benchmarks/StreamingTriangles/` (threshold algorithm) and
  `benchmarks/McGregorVorotnikova20/` (MV20). The exact counter
  (`TriangleCounting/ShunTangwongsan15/`, Shun & Tangwongsan, SPAA 2015) is used
  unmodified for ground truth.
* **ParlayLib** (`algorithm/gbbs/external/parlaylib/`): parallel primitives,
  https://github.com/cmuparlay/parlaylib.
* **Baselines** (`baselines/`) are our re-implementations, in a common
  framework, of: TRIÈST (Stefani et al.), ThinkD (Shin et al.), WRS (Shin et
  al.), GREAT/GREAT+ (Wu et al.), MASCOT (Lim & Kang), DOULION (Tsourakakis et
  al.), MVV16 (McGregor et al.), triangle sparsification (Tsourakakis et al.),
  wedge sampling (Seshadhri et al.), colorful counting (Pagh & Tsourakakis),
  Buriol et al., NaiveScale, FURL, neighborhood sampling (Pavan et al.), and
  MV20 (McGregor & Vorotnikova). See the function docstrings in
  `baselines/streaming_baselines*.py` for per-method citations.

## 9. License

Our code (the `StreamingTriangles`/`McGregorVorotnikova20` benchmarks, the
Python baselines, harness, and plotting) is released for review under the same
MIT license as GBBS (`algorithm/gbbs/LICENSE`). Bundled third-party components
retain their own licenses.

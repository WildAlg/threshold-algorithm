# Datasets

All experiments use the same edge-stream format: one undirected edge `u v`
(space-separated integer vertex ids) per line, with the lines in **arrival
order**. The accuracy experiments then read this stream in a uniformly random
order (the `-rand` flag of the binary / the RNG in the Python harness); the
file order is used only for the natural-order robustness experiment.

Every graph is reduced to a **simple, undirected** graph (self-loops and
duplicate/reverse edges removed) by `reconstruct/preprocess.py` before use.

## Graphs used in the paper (Table 1)

| Graph | vertices | edges (m) | triangles (T) | shipped here? | source |
|---|---:|---:|---:|:---:|---|
| copresence-InVS15 | 219 | 16,725 | 713,002 | **yes** (`copresence`) | Network Repository `copresence-InVS15` (SocioPatterns) |
| soc-RedditHyperlinks | 35,776 | 124,330 | 406,391 | **yes** (`reddit`) | SNAP `soc-redditHyperlinks-body` |
| cit-HepPh | 28,093 | 3,148,447 | 195,758,685 | **yes** (`hepph`) | SNAP `cit-HepPh` |
| sx-superuser | 192,409 | 714,570 | 1,543,161 | pointer | SNAP `sx-superuser` |
| wiki-talk-temporal | 1,094,018 | 2,787,967 | 8,113,676 | pointer | SNAP `wiki-talk-temporal` |
| sx-stackoverflow | 2,584,164 | 28,183,518 | 114,206,974 | pointer | SNAP `sx-stackoverflow` |
| com-orkut | 3,072,441 | 117,185,083 | 627,584,181 | pointer | SNAP `com-Orkut` |
| com-friendster | 65,608,366 | 1,806,067,135 | 4,173,724,142 | pointer | SNAP `com-Friendster` |

The three shipped graphs (`reddit`, `copresence`, `hepph`) are enough to run
the threshold algorithm, the MV20 baseline, the exact counter, and the full
Python baseline suite end-to-end. The remaining graphs are large public
datasets; reconstruct them with the commands below.

## Reconstructing the pointer-only graphs

Each is a public download followed by `reconstruct/preprocess.py` (strip
headers, drop self-loops, dedup to a simple undirected graph, keep arrival
order). Example for the largest two:

```bash
# sx-stackoverflow  (m = 28,183,518 ; T = 114,206,974)
wget https://snap.stanford.edu/data/sx-stackoverflow.txt.gz
gunzip sx-stackoverflow.txt.gz
python3 reconstruct/preprocess.py sx-stackoverflow.txt stackoverflow --relabel

# com-Orkut  (m = 117,185,083 ; T = 627,584,181)
wget https://snap.stanford.edu/data/bigdata/communities/com-orkut.ungraph.txt.gz
gunzip com-orkut.ungraph.txt.gz
python3 reconstruct/preprocess.py com-orkut.ungraph.txt com-orkut.edges --relabel

# com-Friendster  (m = 1,806,067,135 ; T = 4,173,724,142 ; ~31 GB uncompressed)
wget https://snap.stanford.edu/data/bigdata/communities/com-friendster.ungraph.txt.gz
gunzip com-friendster.ungraph.txt.gz
python3 reconstruct/preprocess.py com-friendster.ungraph.txt com-friendster.edges --relabel
```

Other graphs:

```bash
# sx-superuser
wget https://snap.stanford.edu/data/sx-superuser.txt.gz && gunzip sx-superuser.txt.gz
python3 reconstruct/preprocess.py sx-superuser.txt superuser --relabel

# wiki-talk-temporal
wget https://snap.stanford.edu/data/wiki-talk-temporal.txt.gz && gunzip wiki-talk-temporal.txt.gz
python3 reconstruct/preprocess.py wiki-talk-temporal.txt wiki --relabel
```

After preprocessing, the edge count `m` (and, with the exact counter, the
triangle count `T`) reproduces the values in the table above. Vertex ids may
differ from any internal numbering, but the graph is isomorphic, so triangle
counts and all reported errors are unaffected.

## Format check

```bash
head -3 reddit       # -> "u v" integer pairs
wc -l reddit         # -> 124330  (= m, one edge per line)
```

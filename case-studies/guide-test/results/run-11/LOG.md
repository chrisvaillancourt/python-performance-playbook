Fri Jan  1 06:22:35 UTC 2027

Times are the median of 10 runs of the whole program, `uv run` included. Original: 1.54 s.

- Rewrote the program around another structure: 4 forked processes parse blocks of events.jsonl with one regular expression for the usual lines (JSON parser for the rest) and return columns through marshal; records are named tuples; warehouses are visited nearest first and distances computed only if they can matter; waiting orders are indexed by product; csv.reader; own median; no GC, no teardown. 1.54 s -> 0.44 s. Kept.
- Let the workers also compute the distances to the nearest warehouses, and wait for the workers' end only after reading. 0.44 s -> 0.45 s: merging the distances cost more than it saved. Distances dropped, late wait kept.
- PYTHON_JIT=1: 0.44 s, no difference. PYTHON_PYMALLOC_HUGEPAGES=1: 0.47 s, no gain. Not used.
- The simulation only notes its decisions; movements are evaluated in a forked process while the main process evaluates the shipments. 0.44 s -> 0.42 s. Kept.
- Decide from bounds of the distances by cells of half a degree, and compute exact distances only for close calls and for the shipments, which are now evaluated in three parts by three processes. 0.418 s -> 0.385 s. Kept.
- Estimate the backlog with float seconds instead of dividing timedeltas: 0.385-0.397 s -> 0.398 s, no gain. Dropped.
- Each process reads its own part of events.jsonl, CSV rows are picked with itemgetter, uneven shares in the evaluation. 0.376 s -> 0.368 s (taking turns on a now quieter machine). Kept.
- Cheaper estimate of the backlog from the days and seconds of a timedelta, and one call less for each order. 0.370 s -> 0.368 s, within noise. Dropped.
- Start evaluating the history in other processes while the simulation still runs. 0.371 s -> 0.362 s. Kept.
- Two other processes instead of three for the evaluation (shares 0.55, 0.9): 0.358 s -> 0.354 s, within noise, but simpler. Kept.
- Cells of a quarter of a degree for the bounds: 0.361 s -> 0.360 s, no gain. Dropped.
- Python options -I -S (no site module): 0.361 s -> 0.360 s in turns, and 3 ms for an empty program. Kept in RUN.txt.
- Final: original 1.549 s, now 0.359 s (median, as started by RUN.txt).

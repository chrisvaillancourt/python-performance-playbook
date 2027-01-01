Fri Jan  1 06:22:22 UTC 2027

Times are the best of several runs of the whole program on data/, with the start of `uv run`.

- Original: 2.290 s.
- Rewrite: parse in 4 forked processes, nearest warehouse first with early stop, queue of waiting orders for each product, totals kept while replaying, tuples instead of dataclasses, no slow imports, no GC, exit without freeing. 2.290 -> 0.622 s, kept.
- Replay while three other processes still parse the later blocks, and let them compute the distances. First try 0.622 -> 0.820 s, because marshal.load(pipe) reads each object on its own; with one read for each block 0.622 -> 0.477 s, kept.
- PYTHON_JIT=1: 0.477 -> 0.471 s, within noise, not kept.
- No zip for the routes, plain tuples as movements, small first blocks so that the replay starts earlier: 0.461 -> 0.438 s, kept.
- Exact rounded cost only if two warehouses are nearly the same, plain loop to count fillable units: 0.438 -> 0.425 s, kept.
- Option -S (no site module): 0.425 -> 0.421 s, kept in RUN.txt. -I and PYTHON_PYMALLOC_HUGEPAGES=1: nothing more, not kept.
- Start the parsers before the stock is read, more small blocks at the start: 0.442 -> 0.427 s (the machine got slower meanwhile), kept.
- Two parsers instead of three: 0.455 -> 0.453 s and 0.451 -> 0.468 s, not kept.
- PYTHON_JIT=1 again: 0.438 -> 0.440 s and 0.428 -> 0.432 s, not kept.
- Median from a part of the durations instead of sorting all, no import of functools: 0.430 -> 0.425 s, kept.
- Share the sequences of warehouses between routes, so that marshal writes each once: 0.409 -> 0.397 s, 0.411 -> 0.410 s, kept.
- Python 3.15t: 0.397 -> 0.442 s, not kept.
- Compute the routes after the parsing of a block, so that an error there can't make an order malformed, and allow for rounding at opposite places: 0.401 -> 0.396 s, kept.

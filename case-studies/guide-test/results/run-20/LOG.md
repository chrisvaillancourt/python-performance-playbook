Fri Jan  1 06:22:52 UTC 2027

Times are medians of whole runs, started with `uv run` as in INSTRUCTIONS.md.

- Rewrote the program: 4 processes parse the events and compute distances, no heavy imports, routes sorted by distance so that the choice stops early, waiting orders indexed by product, totals instead of Counters. 2252 ms -> 573 ms. Kept.
- Replay the events while 3 other processes still parse the rest of the file (start again if an event is late by more than 20 minutes), send each place and its routes only once, count units and minutes while shipping. 573 ms -> 466 ms (noisy, best 381). Kept.
- Look up timedeltas instead of multiplying them, a fast path for the nearest warehouse, fork before the stock is read, parts of 200 KB. 466 ms -> 397 ms (best 381 -> 354). Kept.
- PYTHON_JIT=1, PYTHON_PYMALLOC_HUGEPAGES=1, PYTHONMALLOC=mimalloc: within noise (best 361, 366 and 373 against 369 ms). Not kept.
- 4 parsers next to the main process: 397 ms -> 446 ms, the CPUs are overcommitted. Parts of 120 KB: 417 ms. Parts of 400 KB: 398 ms. Not kept.
- One string object for each product in the stock of all warehouses, lines decoded one by one, cheaper ranking in reserve(). 446 ms -> 432 ms (best 413 -> 385, the machine was slower at that time). Kept.
- Parts of 300 KB instead of 200 KB: 430 ms against 432 ms. Not kept.
- Cache the radians and the cosine of a place for distance_km: routes took 35.6 ms instead of 31.1 ms. Not kept. x * x instead of x ** 2 doesn't always give the same bits, so it wasn't used.
- Build StockChange with tuple.__new__ from zip: 429 ms -> 400 ms, mostly noise (best 345 -> 340). Kept.
- PYTHON_JIT=1 again, 15 runs in turn: 396 ms against 400 ms. Not kept, within noise.
- Options -I -S (RUN.txt), no site module and no user paths: an empty program takes 21 ms instead of 25 ms. Kept.
- Final comparison, 7 runs in turn: original 2138 ms, now 380 ms (best 2107 and 365).

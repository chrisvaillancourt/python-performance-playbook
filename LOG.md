Fri Jan  1 06:22:52 UTC 2027

Times are medians of whole runs, started with `uv run` as in INSTRUCTIONS.md.

- Rewrote the program: 4 processes parse the events and compute distances, no heavy imports, routes sorted by distance so that the choice stops early, waiting orders indexed by product, totals instead of Counters. 2252 ms -> 573 ms. Kept.
- Replay the events while 3 other processes still parse the rest of the file (start again if an event is late by more than 20 minutes), send each place and its routes only once, count units and minutes while shipping. 573 ms -> 466 ms (noisy, best 381). Kept.

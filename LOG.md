Fri Jan  1 06:22:52 UTC 2027

Times are medians of whole runs, started with `uv run` as in INSTRUCTIONS.md.

- Rewrote the program: 4 processes parse the events and compute distances, no heavy imports, routes sorted by distance so that the choice stops early, waiting orders indexed by product, totals instead of Counters. 2252 ms -> 573 ms. Kept.

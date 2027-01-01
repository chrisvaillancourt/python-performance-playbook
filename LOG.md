Fri Jan  1 06:22:41 UTC 2027

Times are the median of whole runs on data/ including `uv run`, in seconds. One line per change.

- Rewrite: three forked processes parse blocks of events (C JSON scanner, distances ranked per customer, results sent with marshal) while the main process already simulates; integer microseconds, tuples as records, waiting orders indexed by product, best warehouse searched from the nearest outwards, rounding only for near ties, no slow imports. Before 1.571, after 0.287. Kept.

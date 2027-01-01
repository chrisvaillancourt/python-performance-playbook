Fri Jan  1 06:22:28 UTC 2027

Times are the median of the whole program on data/, started with `uv run`. The original takes 1.98 s.

- Rewrote the program in one step: 4 forked processes parse the events and rank the warehouses by distance, results come back with marshal; nearest-first search that stops early and rounds only near ties; waiting orders indexed by product; light classes instead of dataclasses; no slow imports; no garbage collection; exit without cleanup. 1.98 s -> 0.53 s, kept.

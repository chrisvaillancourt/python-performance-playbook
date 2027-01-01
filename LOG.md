Fri Jan  1 06:22:35 UTC 2027

Times are the median of 10 runs of the whole program, `uv run` included. Original: 1.54 s.

- Rewrote the program around another structure: 4 forked processes parse blocks of events.jsonl with one regular expression for the usual lines (JSON parser for the rest) and return columns through marshal; records are named tuples; warehouses are visited nearest first and distances computed only if they can matter; waiting orders are indexed by product; csv.reader; own median; no GC, no teardown. 1.54 s -> 0.44 s. Kept.

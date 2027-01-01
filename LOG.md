Fri Jan  1 06:22:46 UTC 2027

Times are the minimum (median) of about 20 runs of `python program.py data/`, in ms, started from a small timing script without `uv run`.

- Original program: 2065 (2072).
- Rewrite: four forked processes that each index and search a share of the documents and exchange totals; terms cached per token; BM25 parts cached per term; only the best 5 matches ranked; few imports. Why: nearly all time went into per-word and per-posting Python work. 2065 -> 174. Kept.

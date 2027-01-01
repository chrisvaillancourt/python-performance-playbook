Fri Jan  1 06:22:22 UTC 2027

Times are the best of several runs of the whole program on data/, with the start of `uv run`.

- Original: 2.290 s.
- Rewrite: parse in 4 forked processes, nearest warehouse first with early stop, queue of waiting orders for each product, totals kept while replaying, tuples instead of dataclasses, no slow imports, no GC, exit without freeing. 2.290 -> 0.622 s, kept.

Fri Jan  1 06:22:22 UTC 2027

Times are the best of several runs of the whole program on data/, with the start of `uv run`.

- Original: 2.290 s.
- Rewrite: parse in 4 forked processes, nearest warehouse first with early stop, queue of waiting orders for each product, totals kept while replaying, tuples instead of dataclasses, no slow imports, no GC, exit without freeing. 2.290 -> 0.622 s, kept.
- Replay while three other processes still parse the later blocks, and let them compute the distances. First try 0.622 -> 0.820 s, because marshal.load(pipe) reads each object on its own; with one read for each block 0.622 -> 0.477 s, kept.

Fri Jan  1 06:22:23 UTC 2027

Times are the median of 10 runs of the whole program, with `uv run`. The original took 1.467 s.

| Change | Why | Before | After | Kept |
|---|---|---|---|---|
| Rewrite: four forked processes parse and compute distances, and send columns with `marshal`; named tuples in place of dataclasses; warehouses tried from the nearest, stopping when no other can win; waiting orders indexed by product; no slow imports; GC off and `os._exit` at the end | The profile: simulation 1.0 s, parsing 0.3 s, report 0.08 s, imports 0.02 s | 1.467 | 0.465 | yes |

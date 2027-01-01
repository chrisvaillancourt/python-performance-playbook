Fri Jan  1 06:22:30 UTC 2027

Times are for the whole program on data/, median of 15 runs unless noted.

| Change | Why | Before | After | Kept |
|---|---|---|---|---|
| Rewrite: 4 forked processes, each with a part of the bytes; postings for query terms only; term cache by token; top 5 without sorting everything; no re/json/dataclasses/pathlib/typing imports; `-I -S` | Nearly all time went into terms, scoring and excerpts, and all of it can be split | 1754 ms | 158 ms | yes |

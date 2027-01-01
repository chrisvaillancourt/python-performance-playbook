Fri Jan  1 06:22:23 UTC 2027

Times are medians of the whole program in ms, with `uv run` (about 20 of them), on data/.

| Change and reason | Before | After | Kept |
|---|---|---|---|
| Rewrite: 4 processes parse with the C scanner of `json` and rank the nearest warehouses; integer times, tuples as events, nearest warehouse first, queues of waiting orders by product, no slow imports, no garbage collection, `os._exit` | 1565 | 487 | yes |

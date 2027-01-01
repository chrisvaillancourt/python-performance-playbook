Fri Jan  1 06:22:53 UTC 2027
- Original program: 4820 ms (medians of several runs, whole command including uv).
- Rewrite: 4 processes parse the events and measure distances (marshal over pipes), warehouses are tried nearest first with an early stop, rounding only for close costs, waiting orders indexed by sku, named tuples instead of dataclasses, few imports, no gc, `os._exit`: 4820 -> 1730 ms. Kept.
- Interned skus and ids, movements and durations added up by warehouse while shipping, hours found by bisection: 1730 -> 1420 ms. Kept.

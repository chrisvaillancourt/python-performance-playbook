Fri Jan  1 06:22:53 UTC 2027
- Original program: 4820 ms (medians of several runs, whole command including uv).
- Rewrite: 4 processes parse the events and measure distances (marshal over pipes), warehouses are tried nearest first with an early stop, rounding only for close costs, waiting orders indexed by sku, named tuples instead of dataclasses, few imports, no gc, `os._exit`: 4820 -> 1730 ms. Kept.
- Interned skus and ids, movements and durations added up by warehouse while shipping, hours found by bisection: 1730 -> 1420 ms. Kept.
- Three child processes send their results in rounds over larger pipes while the parent parses a smaller part, so that it can rebuild events meanwhile: 1420 -> 1160 ms. Kept.
- Tried the environment variables PYTHON_JIT=1 (1920 ms instead of 1550), PYTHONMALLOC=malloc (1980) and the options -S -E (no clear difference). Not kept.
- Shortcuts in the loops (no list of needs, one access to the time, median by sorting floats) and half angles computed once for each place: 1160 -> about 1070 ms, close to the noise of +-10 %. Kept, compared with the original on 164 random inputs.
- Reuse the timedeltas for driving and for work on a line: replay alone 612 -> 560 ms (median of 9, interleaved in one process), about 40 ms of the program. Kept.

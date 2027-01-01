Fri Jan  1 06:22:28 UTC 2027

Times are the median of the whole program on data/, started with `uv run`. The original takes 1.98 s.

- Rewrote the program in one step: 4 forked processes parse the events and rank the warehouses by distance, results come back with marshal; nearest-first search that stops early and rounds only near ties; waiting orders indexed by product; light classes instead of dataclasses; no slow imports; no garbage collection; exit without cleanup. 1.98 s -> 0.53 s, kept.
- Ranked warehouses with precomputed radians and cosines and flat tuples (fewer objects to send), cached timedeltas: less work for each place. 0.53 s -> 0.50 s, kept.
- Tried the JIT (PYTHON_JIT=1): replay 217 ms -> 217 ms, no gain, not kept.
- Replay counts in integer microseconds instead of datetimes, and ranks far warehouses only on demand: 0.50 s -> 0.50 s, kept because the median and the delays get cheaper.
- Free units in one list per product over all warehouses, interned product names: 0.50 s -> 0.47 s, kept.
- Free-threaded 3.15t with 4 threads instead of processes (no marshal): 0.47 s -> 0.49 s, replay 30 % slower and parsing scales badly, not kept.
- Python options (-I -S, -S -E -O, -X frozen_modules=on): 0.482 s -> 0.479 to 0.488 s, only noise, not kept (no RUN.txt).
- Read the file in small blocks, gave the processes unequal shares so that the first one doesn't wait, and summed movements in one pass: 0.48 s -> 0.47 s, kept.
- Ranking: multiplication instead of ** 2, distances no longer sorted or zipped; local variables in the search: 0.469 s -> 0.436 s, kept.
- Late orders collected while shipping, medians from floats, faster CSV columns, child processes reaped at the end: 0.450 s -> 0.444 s, kept.
- PYTHONMALLOC=mimalloc, PYTHON_PYMALLOC_HUGEPAGES=1, and -I -S again: 0.444 s -> 0.441 s each, within the noise, not kept (no RUN.txt).
- Conditional expression instead of abs, and a bound append method: 0.432 s -> 0.436 s, no gain, not kept.
- Other shares of the file for the processes (first one 0.22, 0.27, 0.29): 0.436 s -> 0.445, 0.432, 0.438 s, within the noise, not kept.

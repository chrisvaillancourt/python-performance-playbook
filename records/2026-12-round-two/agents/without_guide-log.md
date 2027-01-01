# Log of the changes to report.py

Times are medians in ms of the whole program on `data/`, including the start of Python 3.15.3 (GIL build, 4 vCPUs, JIT off). `versions/compare.py` ran the versions in turns, 7 to 25 rounds each. Before and after come from the same run. The machine's speed drifts between runs, so compare only within a row.

| # | Change | Why | Before | After | Kept |
|---|---|---|---:|---:|---|
| 1 | Turn off the garbage collector | Many objects are created, none are garbage | 1930 | 1942 | Yes. No gain at first, but the last version takes 344 instead of 269 without it |
| 2 | Parse the orders with one `json.loads` call | `loads` built a new decoder for each line | 1942 | 1676 | Yes |
| 3 | Count hours by date and hour, format them afterwards | `strftime` ran once per request | 1676 | 1634 | Yes, replaced by 6 |
| 4 | `slots=True` in place of `frozen=True` | Frozen dataclasses are slow to create | 1634 | 1488 | Yes |
| 5 | Turn on the JIT (`PYTHON_JIT=1`) | A free try | 1488 | 1492 | No |
| 6 | Read the log in 1 MB blocks with `findall` and handle columns, without a `Request` object per line | Most time went to Python code per request | 1314 | 731 | Yes |
| 7 | Compute an order's total once, drop the `Item` class and the unused time | Totals were computed twice | 679 | 609 | Yes |
| 8 | `csv.reader` in place of `DictReader` | It built a dict per row | 609 | 575 | Yes |
| 9 | Read the log in 3 forked processes, the orders in the main one | 4 cores | 575 | 367 | Yes |
| 10 | Analyze the orders before waiting for the log | The main process was idle, then busy | 407 | 384 | Yes |
| 11 | Skip order lines without `"paid"` before parsing JSON | A quarter of the orders is cancelled | 384 | 388 | Yes. Lost in noise here, but the last version takes 293 instead of 269 without it |
| 12 | Lazy imports | Shorter start | 388 | 394 | No. Tested again after change 17: 269 with, 268 without |
| 13 | Blocks of 250 kB | Fewer cache misses | 371 | 379 | No. Tested again after change 17: 269 with, 267 with 1 MB |
| 14 | `Process` and `Pipe` in place of `ProcessPoolExecutor` | The executor imports more and starts slower | 379 | 332 | Yes |
| 15 | `gc.freeze()` before exit | Python looks for garbage at exit | 332 | 346 | Yes. Lost in noise here, 277 to 272 when tested again at the end |
| 16 | `heapq.nlargest` for the best customers | It sorted all customers by `Decimal` | 354 | 328 | Yes |
| 17 | Count sessions in the workers, join them at the edges | It took 40 to 80 ms after the workers were done | 328 | 294 | Yes |
| 18 | `os.fork` and `os.pipe` in place of `multiprocessing` | Its import takes about 15 ms | 267 | 262 | No, under 2% for more code |
| 19 | 2 or 4 workers in place of 3 | Better balance? | 262 | 303, 298 | No |
| 20 | Don't send all visits to the main process | Less to pickle | 281 | 291 | No |

Changes 18 to 20 brought less than 3% each, so the work stopped there. Start to end, in turns, 21 rounds: 1599 ms before, 272 ms after.

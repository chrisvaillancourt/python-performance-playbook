`report.py` now takes **272 ms instead of 1599 ms, 5.9 times as fast**. For the data and for all other inputs I tried, its output is byte for byte the same as the original's.

**How I measured**
- I timed the whole program, including interpreter start, on `data/`. It ran as a subprocess of the uv-managed Python 3.15.3 (GIL build, JIT off).
- The time of `uv run` itself is not included.
- Versions took turns, one timing at a time. The first round was dropped and the median taken.
- The headline numbers come from one run of 21 rounds. Original: median 1599, min 1545, max 2530. Final: median 272, min 265, max 312.
- The machine drifted a lot. The original took 1.93 to 2.03 s at the start of the session and about 1.6 s at the end, so compare numbers only within a row of the log.
- Work took about 18 minutes. I stopped because changes 18 to 20 each brought less than 3%.

**What I checked**
- The 9 tests pass unchanged, and the output for `data/` has the same SHA-256 (`35d2b377…`).
- `--verbose` prints the same messages.
- Stdout matches the original on a shuffled log with blank, garbage and CRLF lines, and on a generated data set of another size. Stdout and stderr match on a cut-off log with unknown customers.
- A broken orders file or a failing worker ends the program with an error, not a hang.

**The log** (medians in ms, before and after from the same run)

| # | Change | Why | Before | After | Kept |
|---|---|---|---:|---:|---|
| 1 | Turn off the garbage collector | Many objects, no garbage | 1930 | 1942 | Yes. No gain at first, but a late version takes 344 without it, 269 with it |
| 2 | One `json.loads` call for all orders | `loads` built a new decoder per line | 1942 | 1676 | Yes |
| 3 | Count hours by date and hour, format afterwards | `strftime` ran per request | 1676 | 1634 | Yes, later replaced by 6 |
| 4 | `slots=True` in place of `frozen=True` dataclasses | Frozen ones are slow to create | 1634 | 1488 | Yes |
| 5 | JIT on (`PYTHON_JIT=1`) | A free try | 1488 | 1492 | No |
| 6 | Read the log in 1 MB blocks with `findall`, work on columns, no `Request` object per line | Most time was Python code per request | 1314 | 731 | Yes |
| 7 | Compute order totals once, drop the `Item` class and the unused order time | Totals were computed twice | 679 | 609 | Yes |
| 8 | `csv.reader` in place of `DictReader` | It built a dict per row | 609 | 575 | Yes |
| 9 | 3 forked processes read the log, the main one reads the orders | 4 cores | 575 | 367 | Yes |
| 10 | Analyze the orders before waiting for the log | The main process was idle, then busy | 407 | 384 | Yes |
| 11 | Skip order lines without `"paid"` before parsing JSON | A quarter is cancelled | 384 | 388 | Yes. Noise here, but a late version takes 293 without it, 269 with it |
| 12 | Lazy imports | Shorter start | 388 | 394 | No. Tested again after 17: 269 with, 268 without |
| 13 | Blocks of 250 kB | Fewer cache misses | 371 | 379 | No. Tested again after 17: 269 with, 267 with 1 MB |
| 14 | `Process` and `Pipe` in place of `ProcessPoolExecutor` | The executor imports more | 379 | 332 | Yes |
| 15 | `gc.freeze()` before exit | Python looks for garbage at exit | 332 | 346 | Yes. Noise here; 277 to 272 when tested again at the end |
| 16 | `heapq.nlargest` for the best customers | It sorted all customers by `Decimal` | 354 | 328 | Yes |
| 17 | Count sessions in the workers, join them at the edges | Took 40 to 80 ms after the workers were done | 328 | 294 | Yes |
| 18 | `os.fork` and `os.pipe` in place of `multiprocessing` | The import takes about 15 ms | 267 | 262 | No, too little for more code |
| 19 | 2 or 4 workers in place of 3 | Better balance? | 262 | 303 and 298 | No |
| 20 | Don't send all visits to the main process | Less to pickle | 281 | 291 | No |

**Limits**
- **Small effects:** those of changes 12, 13 and 15 are within or close to the noise. The final file (without 12 and 13) measured 272 ms, and version 16, which has both, 269 ms.
- **Code size:** `report.py` grew from 302 to 428 lines.
- **API:** `Request`, `Item`, `read_requests` and several analysis functions are gone or have other signatures. The functions the tests call still work.
- **Input edge cases that could differ (not tested):**
  - A log whose timestamps have no UTC offset, read in a local time zone with a DST change.
  - User ids of 2^63 or more now raise an error.
  - A status such as `paid` written with JSON `\u` escapes would be skipped.
- **Platforms:** without `fork`, it falls back to the default start method, which I didn't run. The free-threaded build is untested too.

**Files**
- Everything is in `PROGRAM`: `report.py` and `LOG.md`.
- I also left a `versions/` folder there. It holds every step (`v00.py` is the original, `final.py` equals `report.py`) and the timing script `compare.py`. You can delete it.
- To repeat the measurement, run this in that folder: `uv run --no-project -p 3.15+gil python versions/compare.py 21 versions/v00.py versions/final.py`

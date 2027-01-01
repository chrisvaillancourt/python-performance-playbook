report.py now takes 0.390 s instead of 1.624 s (median), about 4.2× faster. The output is byte for byte the same and all 9 tests pass unchanged.

## Times and how I measured them

| | Median | Fastest | CPU time, all processes |
|---|---|---|---|
| Original | 1.624 s | 1.556 s | 1.62 s |
| Final | 0.390 s | 0.321 s | 0.95 s |

- **Method:** 25 runs of each version, alternating. Each run was a fresh `python SCRIPT data` process on 3.15.3 with the GIL. The time includes interpreter start but not `uv`. Every run's output was hashed.
- **Steps 1–15:** median of 7–11 runs per version, one version after the other.
- **Steps 16–28:** 15 runs of each version in turn (9 for steps 23 and 28), because runs with processes vary by 10–20%. Wall-time differences under about 5% there mean little, and CPU time is steadier.
- **Other checks:**
  - `--verbose` prints the same stderr as before.
  - The original and final reports were equal on 12 varied generated folders and 200 random ones with times at the edges of the limits. 27 of the 200 had error bursts, which the supplied data doesn't have.
- **Files:** all in `PROGRAM`. I left `report.py`, `LOG.md`, `original_report.py` (the untouched original) and `compare.py` (the timer). I deleted the temporary versions and check scripts.
- **Stopping:** it took about 15 minutes. I went a few experiments past three small ones in a row.

## Log

| # | Change | Guide line | Before → after | Kept |
|---|---|---|---|---|
| 1 | `gc.disable()` in `main` (the profile showed 21% in GC) | "Build a large structure that stays" | 1.613 → 1.404 | yes |
| 2 | `heapq.nsmallest` for the slowest requests | "Sort to get the first few" | 1.404 → 1.188 | yes |
| 3 | Count by (date, hour), format each hour once | Rule 2, "Do less work first" | 1.188 → 0.995 | yes |
| 4 | One `JSONDecoder`, not `json.loads(line, parse_float=...)` | none | 0.995 → 0.947 | yes |
| 5 | `slots=True` instead of `frozen=True` | "Use `frozen=True` on records made in bulk" | 0.947 → 0.836 | yes |
| 6 | `LOG_LINE.findall(text)` | "Run a pattern on each line" | 0.836 → 0.848 | no gain alone; kept as the base for 9 |
| 7 | `IGNORED_PATHS` as a set | "Test `x in items` more than once" | 0.848 → 0.828 | noise, kept |
| 8 | `functools.cache` on identifier replacement | "Compute the same result again" | 0.828 → 0.846 | no |
| 9 | Work on whole columns, no object per request, sessions in one pass | Rules 2 and 3 | 0.828 → 0.800 | yes |
| 10 | Order total computed once, no `Item` objects or order times | Rule 2, "Read a `@property`" | 0.800 → 0.749 | yes |
| 11 | `csv.reader` with `itemgetter` | "Read CSV with `DictReader`" | 0.749 → 0.723 | yes |
| 12 | All orders parsed as one JSON array | Rule 3 | 0.723 → 0.720 | no |
| 13a | 4 threads on 3.15t | "Splits CPU work into threads" | 0.723 → 0.557 | no |
| 13b | 4 processes, `fork` | "Splits CPU work, but needs the default build" | 0.723 → 0.546 | yes |
| 13c | 4 processes, default `forkserver` | same | 0.723 → 0.642 | no |
| 13d | `InterpreterPoolExecutor` | same | crashed | no |
| 14 | Send visits as `array`, not tuples with datetimes | "Send large data to a worker" (idea only) | 0.546 → 0.490 | yes |
| 15 | Parent reads customers and orders while the workers run (3 or 5 workers: 0.426 / 0.421) | none | 0.490 → 0.404 | yes |
| 16 | `nsmallest` for the best customers | "Sort to get the first few" | 0.416 → 0.423 (CPU 0.89 → 0.88) | noise, kept |
| 17 | Cut-off from `nlargest(10, ms)`, then sort only those requests | Rule 2 | 0.423 → 0.404 (CPU 0.88 → 0.83) | yes |
| 18 | Fill the arrays without a list of pairs | Rule 2 | 0.404 → 0.381 (CPU 0.83 → 0.79) | yes |
| 19 | Possessive `++` in `LOG_LINE` | "Nest quantifiers" | 0.381 → 0.371 (CPU 0.79 → 0.75) | yes |
| 20 | Revenue computed before waiting for the workers | none | 0.391 → 0.415 (CPU 0.88 → 0.95) | noise, kept |
| 21 | Sort durations in the workers | none | 0.415 → 0.361 (0.391 before 20) | yes |
| 22 | Count sessions in the workers, by share of users | none | 0.361 → 0.371 (CPU 0.89 → 0.99) | no |
| 23 | 4 threads on 3.15t with the final algorithm | "Splits CPU work into threads" | 0.359 → 0.449 | no |
| 24a | `lazy import` for our own imports | "Import modules that many runs don't use" | 0.365 → 0.368 | no |
| 24b | `sys.set_lazy_imports("all")` | "Want to know what that would save" | 0.365 → 0.368 (61 → 53 ms with a tiny input) | no |
| 25 | One JSON array, tried again | Rule 3 | 0.377 → 0.366 | no |
| 26 | `compress` for known users, times parsed without a call each | "Call a tiny function millions of times" | 0.383 → 0.373 (another run: 0.377 → 0.412) | noise, kept because it is shorter |
| 27 | 8 / 16 / 32 smaller log parts | none | 0.373 → 0.393 / 0.405 / 0.410 | no |
| 28 | `PYTHON_JIT=1` | Rule 6 | 0.389 → 0.428 | no; the guide's advice to leave it off was right |

## Where the guide misled me or cost time

- **"Run a pattern on each line | `pattern.findall(text)` | 1.66×".** Swapping it in gained nothing (0.836 → 0.848). With seven groups it builds a tuple of strings for every line of the file. It only paid off after I also stopped making an object per request. The row has no "Unless".
- **"`ProcessPoolExecutor` or `InterpreterPoolExecutor` | 3.26× and 3.58× with 4 workers".** The one with the better number crashed with `NotShareableError`. The worker returned an instance of a class defined in the script that was run as `__main__`. The guide says nothing about what interpreters can return, and I didn't look for a workaround.
- **The same row again.** Nothing in it says that the start method matters for a short program. I found the 0.1 s gap between `forkserver` and `fork` by trying both. "Processes start with `forkserver` on Linux since 3.14" describes only what workers inherit, not the cost or how to get `fork` back.
- **"Splits CPU work into threads | Free-threaded build (`3.15t`) | 3.38×".** It lost to processes on the final version, 0.449 s against 0.359 s. One thread on 3.15t took 0.827 s against 0.723 s. The guide does warn that one thread is slower. I didn't try its sharing advice, such as interned keys.
- **"Test `x in items` more than once | a set | 4.00× at 10 items".** With four constants the whole program didn't change measurably.
- **"Hand the whole collection to C".** Good advice overall, but for JSON lines it stayed under 3% in both tries.
- **"Want to know what that would save | `-X lazy_imports=all`".** A quick comparison of 9 runs suggested about 40 ms. A careful one showed 8 ms of startup and nothing measurable on the full run.
- **"Run `python -m profiling.sampling run app.py`".** The profile goes to stdout, mixed with the program's own output. My first run discarded stdout and lost it. The guide should mention redirecting the output or `-o`.
- **`functools.cache` was my mistake.** The guide's "Unless arguments rarely repeat" covers it, and about half the paths are unique.

## What I had to know that the guide didn't say

- `json.loads` with any option builds a new decoder on every call.
- `strftime` is slow. The timestamps note covers only parsing.
- How to split a text file into byte ranges that end at line breaks, and how to merge partial results.
- The program must be reorganized into mergeable summaries before a pool helps. Tuples with datetimes are expensive to pickle and arrays are cheap.
- The parent can work while the pool runs, so the slowest process sets the time. After step 15 that was the JSON parsing in the parent.
- `fork` is safe here because no other threads exist yet, and it copies the disabled-GC setting to the workers.
- Importing `ProcessPoolExecutor` costs about 26 ms, so a tiny input is slower than before (61 ms against 45 ms).
- Once processes are used, wall time gets noisy. I needed alternating runs and CPU time to judge small changes. The guide's "Trusting a difference below 5% from one run" was too mild for that.
- Float timestamps still compare exactly at a 30-minute gap.
- `str.splitlines` also splits on characters such as U+2028, which can appear inside JSON strings.

## Changes that no line of the guide led to

- **Kept:** 4, 15, 20, 21 and the choice of `fork` in 13b. In step 3 only the general rule applied.
- **Dropped:** 22 and 27.
- **Largest of these:** 15, which saved 0.086 s.

## Differences for input unlike the example

- Hours come from the first 13 characters of the timestamp, so the log must use `YYYY-MM-DDTHH`.
- Timestamps without a zone would be read as local time.
- Order times are no longer parsed, so an invalid one goes unnoticed.
- An empty `customers.csv` without a header now raises an error.
- `fork` doesn't exist on Windows, so the program no longer runs there.

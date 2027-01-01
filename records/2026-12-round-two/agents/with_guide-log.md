# Log

| # | Change | Guide line | Before | After | Kept |
|---|---|---|---|---|---|
| 1 | `gc.disable()` in `main` (profile: 21% in `<GC>`) | "Build a large structure that stays: `gc.disable()` while loading" | 1.613 s | 1.404 s | yes |
| 2 | `heapq.nsmallest` for the ten slowest requests | "Sort to get the first few: `heapq.nlargest` or `nsmallest`" | 1.404 s | 1.188 s | yes |
| 3 | Count by `(date, hour)` and format each hour once, not each request | Rule 2, "Do less work first" (nothing on `strftime`) | 1.188 s | 0.995 s | yes |
| 4 | One `JSONDecoder` in place of `json.loads(line, parse_float=...)` | none | 0.995 s | 0.947 s | yes |
| 5 | `@dataclass(slots=True)` in place of `frozen=True` | "Use `frozen=True` on records made in bulk: leave it out" | 0.947 s | 0.836 s | yes |
| 6 | `LOG_LINE.findall(text)` on the whole file, not `match` on each line | "Run a pattern on each line: `pattern.findall(text)`" | 0.836 s | 0.848 s | no gain by itself; kept, because 9 builds on it |
| 7 | `IGNORED_PATHS` as a set | "Test `x in items` more than once: build a set once" | 0.848 s | 0.828 s | within noise; kept, it is as simple |
| 8 | `functools.cache` for replacing identifiers in a path | "Compute the same result again: `functools.cache`" | 0.828 s | 0.846 s | no, half of the paths are unique |
| 9 | Aggregate whole columns (`zip(*rows)`, `map`, `Counter`, one `re.sub` over all paths) with no object per request; parse only the times that are needed; sessions in one pass over sorted visits instead of a list per user | "Hand the whole collection to C", "Do less work first" | 0.828 s | 0.800 s | yes, also prepares 14 |
| 10 | Compute an order's total once and drop the unused `Item` objects and order times | Rule 2, "Do less work first"; "Read a `@property` in a hot loop" | 0.800 s | 0.749 s | yes |
| 11 | `csv.reader` with an `itemgetter` for the columns | "Read CSV with `DictReader`: `csv.reader` and a column index" | 0.749 s | 0.723 s | yes |
| 12 | Parse `orders.jsonl` as one JSON array | "Hand the whole collection to C" | 0.723 s | 0.720 s | no, within noise |
| 13a | Four threads for the log on 3.15t | "Splits CPU work into threads: free-threaded build" | 0.723 s | 0.557 s | no, see 13b (one thread on 3.15t: 0.827 s) |
| 13b | Four processes for the log, `fork` | "Splits CPU work, but needs the default build: `ProcessPoolExecutor`" (nothing on `fork`) | 0.723 s | 0.546 s | yes |
| 13c | The same with the default `forkserver` | the same line, and "Processes start with `forkserver` on Linux since 3.14" | 0.723 s | 0.642 s | no, 13b is faster |
| 13d | The same with `InterpreterPoolExecutor` | the same line | 0.723 s | crashed with `NotShareableError` | no, not pursued |
| 14 | Send visits as `array` of timestamps and users, not a list of tuples with datetimes | "Send large data to a worker" (idea only; arrays pickle as one block) | 0.546 s | 0.490 s | yes |
| 15 | Start the workers first and read customers and orders in the parent while they run (3 and 5 workers were slower: 0.426 s and 0.421 s) | none | 0.490 s | 0.404 s | yes |

From here on `compare.py` runs the versions in turn, 15 times each, because the runs with processes vary more. "CPU" is the time of all processes together.

| # | Change | Guide line | Before | After | Kept |
|---|---|---|---|---|---|
| 16 | `heapq.nsmallest` for the best customers | "Sort to get the first few" | 0.416 s (CPU 0.89) | 0.423 s (CPU 0.88) | within noise; kept, it is as simple |
| 17 | Compare only requests at least as slow as the tenth slowest, found with `heapq.nlargest(10, ms)` without a key | Rule 2, and "Create many small records" | 0.423 s (CPU 0.88) | 0.404 s (CPU 0.83) | yes |
| 18 | Fill the two arrays straight from the columns, without a list of pairs | Rule 2 | 0.404 s (CPU 0.83) | 0.381 s (CPU 0.79) | yes |
| 19 | Possessive `++` in `LOG_LINE` | "Nest quantifiers: possessive `++` or a simpler pattern" (given only for exponential patterns) | 0.381 s (CPU 0.79) | 0.371 s (CPU 0.75) | yes |
| 20 | Compute revenue and best customers before waiting for the workers | none | 0.391 s (CPU 0.88) | 0.415 s (CPU 0.95) | within noise; kept, it only moves two lines |
| 21 | Sort the durations in the workers, so that `quantiles` merges sorted runs | none | 0.415 s (CPU 0.95) | 0.361 s (CPU 0.89) | yes |
| 22 | Count sessions in the workers, one share of the users in each | none | 0.361 s (CPU 0.89) | 0.371 s (CPU 0.99) | no, the transfer costs what it saves |
| 23 | Four threads on 3.15t with the final algorithm | "Splits CPU work into threads" | 0.359 s (CPU 0.88) | 0.449 s (CPU 1.13) | no |
| 24a | `lazy import` for argparse, csv, json, statistics, heapq, multiprocessing, `ProcessPoolExecutor` | "Import modules that many runs don't use: `lazy import`" | 0.365 s (CPU 0.94) | 0.368 s (CPU 0.94) | no, every run uses them |
| 24b | `sys.set_lazy_imports("all")` before the other imports | "Want to know what that would save: `-X lazy_imports=all`" | 0.365 s (CPU 0.94) | 0.368 s (CPU 0.98) | no. It saves 8 ms of startup with a tiny input (61 to 53 ms), which is lost in the noise here |
| 25 | Parse `orders.jsonl` as one JSON array, tried again now that the parent is the slowest process | "Hand the whole collection to C" | 0.377 s (CPU 0.94) | 0.366 s (CPU 0.92) | no, under 3%, and errors no longer name the line |
| 26 | Select known users with `compress` and parse times without a call for each | "Call a tiny function millions of times: write it out, or pass a batch" | 0.383 s (CPU 0.87) | 0.373 s (CPU 0.87) | within noise (another run said 0.377 s to 0.412 s); kept, it is shorter |
| 27 | 8, 16 or 32 smaller parts of the log for 4 workers | "Tasks under 0.25 ms must be grouped" (nothing on tasks that are too large) | 0.373 s (CPU 0.87) | 0.393, 0.405, 0.410 s (CPU 0.86, 0.80, 0.73) | no, slower although it takes less CPU time |
| 28 | `PYTHON_JIT=1` on the final program | "Leave the JIT off unless you have measured" | 0.389 s (CPU 0.90) | 0.428 s (CPU 1.03) | no |

Final: 1.624 s before, 0.390 s after (median of 25 runs each, in turn; fastest runs 1.556 s and 0.321 s).

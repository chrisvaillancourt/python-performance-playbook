# Cross-check, part c: concurrency, io, numbers, case study, root files, review record

I read commit ae842a0. While I worked, 1b9dafe arrived. I read its diff for my files, and every finding below still applies to it. I changed nothing in the repository. My scripts are in `SCRATCH/cross/c`. My timings are rough, because other agents shared the machine. I report only large effects, or ones I saw at least twice.

## A. Makes a reader do the wrong thing

### 1. concurrency/free-threaded-scaling: the 1.23× for containers does not come from threads
- **Sentence:** "Building dicts and lists was only 1.23× faster with four threads."
- **Problem:** The one-thread baseline builds one list of 40,000 records, and the four threads build four lists of 10,000. One thread that builds the same four lists in turn is far faster than four threads. So on the free-threaded build, threads make this job slower. The same effect explains the 1.28 to 1.48× on the default build, which the note leaves unexplained.
- **Evidence:** `gcthreads2.py` and `gcthreads4.py` use the functions of bench.py. Medians:

| Build | one thread, one list | one thread, four lists | four threads |
|---|---|---|---|
| free-threaded (3 runs) | 20.3 / 20.1 / 22.6 ms | 5.84 / 5.81 / 5.84 ms | 13.5 / 13.4 / 13.6 ms |
| default (3 runs) | 12.4 / 12.3 / 12.3 ms | 7.72 / 7.67 / 7.45 ms | 8.10 / 8.24 / 8.01 ms |
| free-threaded, gc off (1 run) | 6.88 ms | 5.81 ms | 3.55 ms |

  If all lists are kept until the end (`gcthreads3.py`, free-threaded, one run), one thread with four lists took 15.4 ms and four threads 21.3 ms. The integer job is not affected: 18.4 ms with one part and 18.7 ms with four.
- **Replacement:** "Building dicts and lists gained nothing from threads. The table shows 1.23× with four, but that comes from the shorter lists: one thread that built the same four lists one after another was about 2.3× faster than the four threads, because the collector had fewer objects to look through. [Pausing the collector](../../interpreter/pause-gc/README.md) did help: one thread became 2.92× faster, and four threads 5.5 to 6.5×."
- **Below the table, add:** "The gains of the default build in the second case have the same cause."
- The conclusion depends on this, so add a variant "1 thread, the same four parts" to bench.py.

### 2. concurrency/worker-pools: a noisy run replaced a calm one and turned a result around
- **Sentences:** "both were about 2× faster than a loop" and "processes showed no clear gain" (0.25 ms).
- **Problem:** In the published run, 32 of 51 timings are noisy, and `runs/` has no second one. `AGENTS.md` asks for another run above a fifth, and for a repeat. The table of 30 December (`git show 1a52bb7:techniques/concurrency/worker-pools/README.md`) used the same work and sizes on the same CPU model, and its timings vary by 0 to 10%.
- **Evidence** (default build, `wp.py` is one short run today):

| Case | December | In the note | wp.py |
|---|---|---|---|
| 5 ms, interpreters / processes | 3.58× / 3.26× | 2.07× / 2.16× | 2.54× / 2.56× |
| 0.25 ms one by one, interpreters / processes | 2.41× / 1.55× | 1.62× / within noise | 2.00× / 1.46× |
| 20 µs one by one, interpreters / processes | 3.10× / 6.11× slower | 3.53× / 6.66× slower | about 3.4× / 3.5× slower |

  The note's own JIT column also shows 1.42× for processes at 0.25 ms.
- **Fix:** measure again at a calmer time. Until then, in paragraph 1: "With four workers and 16 tasks of about 5 ms, both were 2.1 to 3.6× faster than a loop, depending on how busy the shared machine was." Delete "This run was noisy, and an earlier one reached more than 3×."
- **Paragraph 2:** "Even at 0.25 ms groups were better: with single tasks, interpreters were 1.6 to 2.4× faster than the loop and processes at most about 1.5×. In groups of ten, both were more than 2× faster."
- `GUIDE.md` line 80, "About 2× with 4 workers", becomes "2 to 3.6×".

### 3. concurrency/shared-iterators: `map` hands out neither every error nor every finished result
- **Sentences:** "The calling thread reads a few batches ahead, and gets the results and every error" and "Either way, `batched` drops the rows of the unfinished batch."
- **Problem:** The iterator ends at the first error. If `read_rows` fails, the error arrives while `map` reads ahead, before it has handed out the results of batches that are already done.
- **Evidence:** `conc2.py`, batches of 200, `buffersize=8`, the source fails at row 4,300. A plain loop hands out 21 results. `map` handed out 13, although 19 batches had been handled. In `conc1.py` the source fails at row 430, and `map` handed out no result at all. With errors in batches 20 and 40, only the error of 20 arrives.
- **Replacement 1:** "The calling thread reads a few batches ahead, and gets the results up to the first error:"
- **Replacement 2:** "If `read_rows` fails, `map` raises the error at once, and the results of up to `buffersize` batches that it has read ahead are lost. With threads of your own, only one of them gets the error, and the others end as if they had seen all rows. Either way, `batched` drops the rows of the unfinished batch."

### 4. concurrency/uvloop and eager-tasks: the two pieces of advice don't work together
- **Sentence** (uvloop): "The program starts many tasks that hardly touch the network. Try [eager tasks](../eager-tasks/README.md) first."
- **Problem:** With uvloop 0.24.0, `asyncio.eager_task_factory` silently does nothing on 3.14 and 3.15, and raises a `TypeError` on 3.13. uvloop passes `eager_start=None` to the factory (`loop.pyx`, line 1423).
- **Evidence:** `uvl.py` with the factory set. asyncio prints `['task', 'next line']`, uvloop prints `['next line', 'task']`. `create_task(..., eager_start=True)` works with both. On 3.13: "factory() got an unexpected keyword argument 'eager_start'".
- **Add** to both notes: "With uvloop 0.24.0, `asyncio.eager_task_factory` has no effect on 3.14 and 3.15, and fails on 3.13. Pass `eager_start=True` to each task there."

### 5. concurrency/shared-state: functions are not safe in general
- **Sentence:** "Functions and classes are, unless they come out of a list or a dict."
- **Problem:** A function made in a function, so most decorated ones, is also counted when it comes out of a tuple, an attribute or a closure. The table in sharing-objects says so.
- **Evidence:** `shared1.py` on 3.15t, one thread against four, same total work:
  - nested function in a tuple: 9.9 → 57.3 ms
  - nested function in an attribute: 9.5 → 58.3 ms
  - top-level function in a tuple: 8.8 → 2.9 ms
- **Replacement:** "Classes and functions that are defined at the top level of a module are, unless they come out of a list or a dict. Most decorated functions aren't, unless you call them by a global name."

### 6. numbers/numpy: the cause of the JIT slowdown can be found, and it has a remedy
- **Sentence:** "With the JIT on, NumPy needed 147 µs for 100,000 numbers in place of 37.7 µs, in every run of this benchmark. The cause isn't known."
- **Cause:** memory. With the JIT on, the C library gives the memory of each result back to the system and asks for it again, so every call causes page faults.
- **Evidence:** `faults.py` runs this one benchmark as a single pyperf worker:

| Setting | Time | Page faults in the whole run |
|---|---|---|
| JIT off | 41, 72, 42 µs | about 19,600 |
| JIT on | 229, 233, 235 µs | about 1,000,000, or 70 for each call |
| JIT on, `MALLOC_TRIM_THRESHOLD_` and `MALLOC_MMAP_THRESHOLD_` at 256 MiB | 78, 74, 75 µs | about 16,900 |

  `npjit2.py`, JIT on, `out=buffer`: 37 and 38 µs, no page faults.
- **Replacement** for the last sentence: "The time goes into memory, not into the calculation: the C library gave the memory of each result back to the system and asked for it again, which caused about 70 page faults for each call, and none without the JIT. Writing into one buffer with `out=` avoids that."
- Put a script like `faults.py` beside bench.py, so that the claim has a source in the repository.

### 7. concurrency/large-arguments: the same `parse` won't work on a `memoryview`
- **Code:** `thread_pool.submit(parse, data)` and then `interpreter_pool.submit(parse, memoryview(data))`.
- **Problem:** The worker gets a `memoryview`, which has no `split` or `decode`. `json.loads` raises `TypeError: the JSON object must be str, bytes or bytearray, not memoryview`. Passing plain `bytes` works and copies the data once, which the note doesn't mention.
- **Evidence:** `pools.py`. `interp_bytes.py`, default build, medians for `bytes`: 0.09 ms for 100 KB, 0.24 ms for 1 MiB, 1.6 ms for 16 MiB. The `memoryview` took 0.08 to 0.09 ms at each size.
- **Add** after the code: "The worker then has a `memoryview`. `zlib`, `struct` and NumPy read it, but `json.loads` and methods such as `split` need `bytes`. In that case pass the `bytes` themselves. An interpreter copies them once, which took about 1.6 ms for 16 MiB."

### 8. Edge cases that change behavior without a word in the note
- **io/csv-rows:** for an empty file, `next(rows)` raises `StopIteration`, where `DictReader` gives no rows (`io1.py`). Add to "Don't use it when": "The file may be empty. `next(rows)` then raises `StopIteration`, where `DictReader` returns no rows."
- **numbers/statistics:** with NaN or infinity, `stdev` raises `ValueError: inf or nan encountered in data`, and the `math.dist` formula returns `nan` or `inf` (`num.py`). Add: "The data may hold NaN or infinity. `stdev` raises a `ValueError`, and the formula returns `nan` or `inf`."

## B. Wrong numbers and facts

9. **io/write-lines:** "`print(line, file=file)` was 1.64× slower than `write`, and `flush=True` made it 7.44× slower" reads as 7.44× slower than `print`. It is 11.4 / 2.51 = 4.5× against `print`, and 7.44× against `write`. Replacement: "Compared with `write`, `print(line, file=file)` was 1.64× slower, and with `flush=True` 7.44× slower, because every line then goes to the operating system by itself."
10. **case-studies/daily-report:** "1.24× is far from the 8.44× in the guide". `GUIDE.md` and the note now say 8.30×, and 3.95× with a `key`, which this step uses. Replacement: "but 1.24× is far from the 3.95× that the guide gives for records with a `key`."
11. **case-studies/daily-report:** "A test with more programs and more runs is in [guide-test]". That folder holds only the plan and the programs. Replacement: "A test with more programs and more runs is planned in [guide-test](../guide-test/README.md). It has no results yet."
12. **numbers/math-functions:** "The numbers are neither `int` nor `float`, such as `Decimal`. `sumprod` then falls back to a slower path" stands under "Don't use it when". The decimal note measured 1.18× faster for that case. I got 1.14× for `Decimal` and 1.02× for `Fraction`. Replacement: "You expect a gain for `Decimal` or `Fraction`. `sumprod` accepts them, but was only 1.18× faster than a loop for [`Decimal`](../decimal/README.md)."
13. **io/pickle-buffers**, three sentences:
    - "Through a socket with `makefile()` it was 3 to 4× faster" holds only for the default build. The free-threaded build had 2.04× and 2.61×, the JIT 2.44× and 4.27×. Replacement: "... it was 3 to 4× faster on the default build, and 2 to 2.6× on the free-threaded one."
    - "`record["data"]` is then the object you passed in `buffers`" is wrong if the sent buffer was read-only. With `bytes` sent and a `bytearray` received, the result is a `memoryview` (`io1.py`). Add: "If the sender's buffer was read-only, such as `bytes`, you get a read-only `memoryview` of it instead."
    - "With `bytes`, NumPy arrays come back read-only, and a `PickleBuffer` has no length and no index" mixes two cases. Replacement: "If you receive into `bytes`, NumPy arrays come back read-only. Within one program, pass `buffer.raw()`, not the `PickleBuffer` itself, which has no length and no index."
14. **concurrency/uvloop**, two sentences:
    - "Two other runs on busier machines gave smaller gains" is followed by 1.31× for the `Protocol`, against 1.29× in the table. Replacement: "gave similar or smaller gains".
    - The first paragraph says "needed 13 to 24% less CPU time in three runs" without the limit that the guide now has. Add: ", but in two of them the difference was within noise".
15. **concurrency/shared-iterators:** "`map` needs 20 to 30 µs more for each batch". From the table (100 batches in each case) it is 18 to 29 µs in the first case and 20 to 34 µs in the second. Replacement: "about 20 to 35 µs".
16. **io/timestamps** (new in 1b9dafe): "Python refuses to compare the two" is true for `<` only. `==` is silently `False`. Replacement: "Comparing the two with `<` raises a `TypeError`, and `==` is always false."

## C. The rest

17. **records/2027-01-review-of-round-one/README.md** doesn't mention `repeats.md`, which is no report and was written after the corrections. Add: "[repeats.md](repeats.md) is newer. It lists the ratios that moved between two runs of the corrected benchmarks."
18. **repeats.md:** "Each note has the calmer run" is not true for worker-pools (see 2). It lists one run with 32 of 51 noisy timings, and the calm run of December isn't mentioned.
19. **README.md**, allowed domains: "The others hold the documentation that the notes link to". Three links go to `numpy.org`, which is missing from the list and blocked in this session. Add `numpy.org`.
20. **io/search-large-file** recommends `google-re2` without saying that it has no wheel for the free-threaded build (PyPI, 1.1.20261208). The notes on orjson and zstandard do say that. Add: "It has no wheel for the free-threaded build."
21. **AGENTS.md**, Layout: `tests/test_claims.py` is missing, although two notes link to it. Add: "`tests/test_claims.py`: checks statements of the notes that aren't timings."
22. **concurrency/uvloop**, language: "uvloop's share of the gain should be larger" is hard to follow. Replacement: "Where they cost less, the gain from uvloop should be larger."

## Checked and found right
- **Notes:** sharing-objects, simple-queue, start-workers, subprocess-wait, directories, disabled-logging, json-dump, json-encoders, path-strings, read-lines, sqlite-inserts, sqlite-wal, zstandard, zstd-dictionaries, decimal. eager-tasks is right apart from the addition in 4.
- **Other files:** The remaining numbers in the case study agree with its tables. The commands and cloud steps in `README.md` agree with `scripts/bench.py` and the Claude Code documentation.

## Not verified
- I didn't rerun `matrix.py` (four CPUs for minutes), `kernel_time.py`, `measure_steps.py` or `compare_agents.py`.
- I couldn't open the links to numpy.org.
- The statements about Windows, macOS and power failures rest on documentation or weren't tested.

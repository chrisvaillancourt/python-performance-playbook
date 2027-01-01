# Findings: concurrency and interpreter notes

Scripts are in this folder. Each timing was seen in two separate runs unless it says otherwise. The machine was shared (load about 2.5 to 3.7), so read the ratios as rough. "Default" is 3.15.3 with the GIL and the JIT off, "FT" is 3.15.3t.

## A. Following the text breaks something, or makes it slower

### 1. No note says that a process pool now needs `if __name__ == "__main__":`

- **Where:** `worker-pools`, the snippet `with ProcessPoolExecutor() as pool:` and "Processes always work." GUIDE.md, "Changes that can surprise you": "Processes start with `forkserver` on Linux since 3.14. Workers don't inherit what the parent had loaded. Pass it, or load it with `initializer=`."
- **Problem:** The most common break is missing. A Linux script that starts its pool at module level worked with `fork` and now crashes. The snippet, pasted into a script as it stands, does that. A search for `__name__` in the concurrency notes, GUIDE.md and the case study's README finds nothing.
- **Evidence:** `t/noguard.py`, a five-line script with the note's pattern. On 3.13 it prints `9900`. On 3.15 it ends in `BrokenProcessPool: A process in the process pool was terminated abruptly`. The documentation has the rule under "Safe importing of main module" in `multiprocessing.rst`, for *spawn* and *forkserver*.
- **Status:** confirmed.
- **Fix:** Put the guard in the snippet. In GUIDE.md: "Processes start with `forkserver` on Linux since 3.14. A script that starts a pool outside `if __name__ == "__main__":` now fails with `BrokenProcessPool`, and workers don't inherit what the parent had loaded." Replace "Processes always work" with "Processes work with any extension".

### 2. `large-arguments`: at the stated limit of 100 KB, `SharedMemory` is about 2× slower, not faster

- **Where:** "Use it when: Arguments or results are larger than about 100 KB". Only 16 MiB was measured. GUIDE.md doesn't repeat the limit.
- **Problem:** Creating, attaching and removing a segment costs more than pickling 100 KB. The limit holds for a `memoryview` to an interpreter, not for processes.
- **Evidence:** `large_args.py`, median in µs, the worker reads one byte:

  | Size | process, bytes | process, SharedMemory | process, one segment reused | interpreter, bytes | interpreter, memoryview |
  |---|---|---|---|---|---|
  | 100 KB, run 1 / 2 | 166 / 198 | **331 / 361** | 132 / 156 | 99 / 105 | 48 / 52 |
  | 300 KB | 469 / 498 | 564 / 573 | 267 / 235 | 196 / 152 | 129 / 85 |
  | 1 MB | 1,023 / 1,233 | 991 / 1,114 | 361 / 418 | 289 / 323 | 162 / 154 |

  FT at 100 KB, one run: 285 against 466.
- **Status:** confirmed. The exact crossover, near 1 MB here, should be measured on a quiet machine.
- **Fix:** "For processes, larger than about 1 MB. Below that, a new segment costs more than it saves. Reusing one segment pays off earlier." Add sizes as `CASES`, and a variant with a reused segment. It was also the fastest way to a process at 16 MiB (6.3 and 11.2 ms, against 16.9 and 25.5 ms for a new segment).

### 3. `large-arguments`: the `SharedMemory` snippet leaks, and loses the length

- **Where:** the snippet `memory = SharedMemory(create=True, size=len(data))` … `process_pool.submit(parse_shared, memory.name)`, and "so that the worker's resource tracker doesn't try to delete it".
- **Problem and evidence:**
  - There is no `close()` or `unlink()`, and the text doesn't ask for them. `bench.py` does both. Each call leaves a segment in `/dev/shm` until the program ends. `shm_track.py`: three calls leave three segments, and Python warns about "3 leaked shared_memory objects" at exit.
  - Only the name is passed. The documentation says that the block "may be larger or equal to the size requested" on some platforms. The worker then parses padding too. Pass `len(data)` as well.
  - The reason given for `track=False` is wrong for a pool. Processes started by `multiprocessing` "share a single resource tracker process" (documentation of `track`). A pool worker that attached with `track=True` and exited did not remove the segment (`shm_track.py`). The flag matters for processes started in another way, such as with `subprocess`.
  - When `/dev/shm` is too small, the copy kills the process with SIGBUS and raises no exception. `shm_small.py` with an 8 MB tmpfs in a private mount namespace: `Bus error`, exit code 135. Containers often have a small `/dev/shm`. Docker's default is 64 MB (from memory, not checked here).
- **Status:** confirmed, except the padding, which comes from the documentation and wasn't seen on Linux.
- **Fix:**
  ```python
  memory = SharedMemory(create=True, size=len(data))
  try:
      memory.buf[: len(data)] = data
      result = process_pool.submit(parse_shared, memory.name, len(data)).result()
  finally:
      memory.close()
      memory.unlink()  # otherwise it stays in memory until the program ends
  ```
  Add under "Don't use it when": "`/dev/shm` is small, as in many containers. Writing past its limit kills the process with a bus error."

### 4. `pause-gc`: the snippet keeps the garbage of the load forever

- **Where:** `gc.disable()` … `gc.enable()`, then `gc.freeze()  # optional: leave what is alive now out of every later collection`. GUIDE.md repeats it: "`gc.disable()` while loading, then `gc.freeze()`".
- **Problem:** `gc.freeze()` freezes everything that is tracked, not only what is alive. Cyclic garbage piles up while the collector is off, and the next line makes it permanent. `bench.py` calls `gc.collect()` before `gc.freeze()`, but the snippet and GUIDE.md don't.
- **Evidence:** `freeze_leak.py`. The load makes 5,000 dead objects in cycles of 10 kB each. After the snippet and three full collections, 5,000 of 5,000 are still in memory. With `gc.collect()` before `gc.freeze()` it is 0. Same result on FT.
- **Status:** confirmed, and it doesn't depend on timing.
- **Fix:** Add `gc.collect()  # first free the cycles that the load left behind` before `gc.freeze()`. In GUIDE.md: "`gc.disable()` while loading, then `gc.collect()` and `gc.freeze()`".

### 5. `one-type-per-loop`: converting a mixed list for one pass makes it slower, and GUIDE.md shows a gain that the advice can't give

- **Where:** "so converting everything to `float` still wins" and "A numeric list mixes `int` and `float`. Convert it once at the start." GUIDE.md, column "Gain": "mixed numbers 1.60× slower than integers".
- **Problem:** (a) The cost of converting isn't measured or mentioned. (b) The advice is to convert to `float`. By the note's table that gains 128 / 102 = 1.25×, not 1.60×, because 1.60× compares with a list of integers that the reader doesn't have. (c) Converting changes results: integers above 2**53 lose digits. The note doesn't say so.
- **Evidence:** `one_type.py`, default, 6,000 numbers, four runs: the mixed loop took 171 to 175 µs. Converting with a comprehension and then running a float loop took 255 to 265 µs (1.5× slower), and with `list(map(float, xs))` 201 to 203 µs. The comprehension alone costs about 142 µs and the note's loop saves about 39 µs per pass, so it pays off after about four passes.
- **Status:** confirmed.
- **Fix:** "Convert it once if you go over it several times. Converting cost as much as about four passes save. Integers above 2**53 lose precision." GUIDE.md: "mixed numbers 1.25× slower than all `float`".
- **Suspicion in the same benchmark:** the "all float" loop is `number * 2` with an integer 2, so it mixes types too. With `2.0` and `total = 0.0` it took 111 to 116 µs against 132 to 135 µs. So "Floats alone were 1.28× slower" is mostly the integer constant. Use `2.0` for the float variant.

## B. The number doesn't show what the sentence says

### 6. `shared-state`: "11.4× faster than one thread" compares different work

- **Where:** "Counting in a local variable and adding the result once was 11.4× faster than one thread." Not in GUIDE.md.
- **Problem:** The one thread takes a lock 100,000 times, the four threads four times. Four threads can't be 11 times faster than one at the same work. Most of the gain comes from dropping the lock, and one thread gets it too.
- **Evidence:** `shared_state1.py` on FT. One thread with a lock for each step: 10.6 and 10.4 ms. One thread that counts locally: 3.15 and 3.32 ms, so 3.1× to 3.4× without any parallelism. The note's default column shows the same: 2.86× with the GIL on.
- **Status:** confirmed.
- **Fix:** Add the variant `1 thread, count locally and add once`. Then say: "Counting locally made one thread about 3× faster, and four threads N× faster than that." Measure N on a quiet machine.

### 7. `shared-state`: the copies and the baseline belong to another thread, which makes them about 3× slower to read

- **Where:** "When each thread had its own copy, reading was 1.80× faster", and "took 5.33× as long as from one".
- **Problem:** `SHARED` and `OWN` in `bench.py` are made by the main thread. On FT only the thread that made an object counts its references the cheap way (PEP 703, biased reference counting). So the "1 thread" baseline is handicapped, and so are the copies. The note's own snippet makes the data inside the thread, which wasn't measured.
- **Evidence:** `ownread.py` on FT, one thread at a time. Objects made by the main thread took 4.48 and 4.51 ms. Made by the thread itself, they took 1.42 and 1.54 ms. Default: 1.13 and 1.11 ms, no difference. With four threads (`shared_state1.py`, unreliable) it was 5.70 and 5.68 ms against 1.84 and 1.79 ms.
- **Status:** the effect on one thread is confirmed. The four-thread ratio has to be measured.
- **Fix:** Add `1 thread, objects made in the thread` and `4 threads, each makes its own`. Change the advice to "Make the copy inside the thread that uses it." `sharing-objects` gives 1.31× for the same effect with other data, so give both or a range.

### 8. GUIDE.md "Choose a build": ratios with different baselines stand next to each other

- **Where:** "Splits CPU work into threads | Free-threaded build | 3.38× with 4 threads", above "`ProcessPoolExecutor` or `InterpreterPoolExecutor` | 3.26× and 3.58×". Also `worker-pools`: "On the free-threaded build use `ThreadPoolExecutor`, which was 3.74× faster."
- **Problem:** The first ratio is against one thread on the slower FT build, the others against a loop on the default build. The table is there to choose a build, and it suggests that FT is about as fast as interpreters, or faster. For independent tasks the notes show no advantage of FT.
- **Evidence:** arithmetic from the `worker-pools` table. 16 tasks: FT threads 26 ms, interpreters on the default build 23.3 ms, processes 25.6 ms. Against the same default loop (83.3 ms) that is 3.20×, 3.58× and 3.26×. 1,000 tiny tasks: FT threads 8.79 ms, processes with `chunksize` on the default build 7.71 ms. Only at 0.25 ms a task was FT ahead: 11.5 ms against 13.1 and 16.1 ms. In `free-threaded-scaling`, 13.3 / 4.18 = 3.18× against one thread on the default build.
- **Status:** confirmed by arithmetic.
- **Fix:** "3.18× with 4 threads against one thread on the default build. For independent tasks, processes and interpreters on the default build were about as fast. Choose this build when workers need the same large data or can't pickle it." Also replace "One thread is slower" with the number from the `choose-a-build` table: 1.05× to 1.43× slower than default 3.15 (float arithmetic 72 / 50.2). That table and its text give only the ratio to 3.14.

### 9. `large-arguments`: 203× is for a worker that reads one byte, and the note doesn't say so

- **Where:** "To an interpreter in the same process, a `memoryview` was 203× faster". GUIDE.md: "2.19× and 203× for 16 MiB".
- **Problem:** Only the docstring of `bench.py` says that the worker reads a single byte. What is saved is a fixed time per megabyte, and any worker that reads its data sees a small ratio.
- **Evidence:** `large_args.py`, 16 MiB, the worker computes `zlib.crc32`: process with bytes 46.9 and 57.4 ms, interpreter with `memoryview` 12.9 and 23.2 ms. That is 3.6× and 2.5×.
- **Status:** confirmed.
- **Fix:** Say in the first paragraph that the worker reads one byte, and give the saving as time: "about 12 ms for 16 MiB". Use the same in GUIDE.md. Add a case where the worker reads everything.

### 10. `eager-tasks`: for the case it recommends, looking in the cache first is far better

- **Where:** "Use it when: Most calls are answered from a cache, a buffer or a pool, and only some have to wait." GUIDE.md: "Start tasks that often finish at once | The eager task factory | 1.91×".
- **Problem:** The benchmark has "none wait" and "all wait", but not the recommended mix. The expert's answer is missing: look up the cache in plain code, and make tasks only for the misses. The note's `await` in a loop doesn't help here, because the waits would follow each other.
- **Evidence:** `eager.py`, 1,000 calls, median of 60, against plain `gather`:

  | Calls that wait | eager factory | cache first, `gather` for the misses |
  |---|---|---|
  | 1% | 1.72× / 1.69× | 13.4× / 12.1× |
  | 5% | 1.68× / 1.70× | 8.1× / 8.2× |
  | 20% | 1.51× / 1.51× | 3.4× / 3.5× |
- **Status:** confirmed.
- **Fix:** Add the case and the variant, and lead with it: "If you can tell without awaiting, check first and create tasks only for the misses. Use the eager factory when the check is hidden inside a library."
- **Also wrong:** "The time saved is a few microseconds for each task." By the note's table it is (2.58 − 2.37) ms / 1,000 = 0.2 µs for a task that waits, and 0.9 µs for one that doesn't.

### 11. `pause-gc`: real loaders gain much less than 1.81× and FT 3.08×

- **Where:** the first paragraph, and the GUIDE.md row "Build a large structure that stays | 1.81×, FT 3.08×".
- **Problem:** The benchmark builds `{"id": i, "tags": [i]}`, close to the cheapest containers there are. "Use it when" names datasets, indexes and configuration, where parsing takes most of the time.
- **Evidence:** `gc_load.py`, collector on against off, 50,000 records, two runs each:

  | | default | FT |
  |---|---|---|
  | the note's records | 2.35× / 2.37× | 4.74× / 5.08× |
  | `json.loads` | 1.42× / 1.36× | 1.35× / 1.30× |
  | `pickle.loads` | 1.60× / 1.68× | 1.30× / 1.32× |
  | `csv.DictReader` | 1.20× / 1.16× | 1.49× / 1.58× |

  It also depends on the size: the same records at 500,000 gained 3.7× and 3.9× on the default build.
- **Status:** confirmed.
- **Fix:** Add a `json.loads` case, and put its ratio in GUIDE.md: "1.81× for bare dicts and lists, about 1.4× for `json.loads`".

### 12. GUIDE.md: "`json.dumps` with many strings | 1.81×" drops the condition

- **Where:** the table "What an upgrade from 3.14 brings by itself". The note says "strings that need no escaping".
- **Problem:** One quote, newline or non-ASCII letter in each string removes the gain.
- **Evidence:** `std314.py`, 1,000 strings of 40 characters, 3.14 against 3.15 in µs, two runs. Plain ASCII: 121 → 76, 118 → 76. One `"` in each: 102 → 103, 101 → 103. One `\n`: 117 → 126, 115 → 126. One `é`: 95 → 105, 95 → 106. A list of small dicts: 205 → 176, 203 → 177 (1.15×). The changelog has the same condition: "if they consist solely of characters that don't require escaping".
- **Status:** confirmed.
- **Fix:** "`json.dumps` of plain ASCII strings without quotes or line breaks | 1.81×, nothing for other strings".

### 13. `shared-iterators`: one thread without a lock beats every variant, and it isn't in the table

- **Where:** "Taking 200 items at a time was 2.41× faster than taking them one by one, and 4.65× faster on the free-threaded build." GUIDE.md: "2.41×, FT 4.65×".
- **Problem:** The baseline is four threads that fight over a lock for each item, with no work on the items. The reader doesn't learn that, for cheap items, sharing is a loss even with batches.
- **Evidence:** `iters.py`, default: `sum(numbers())` without threads 0.45 ms in both runs, four threads with batches 0.74 and 0.73 ms, item by item 2.31 ms. FT: 0.85 against 1.35 and 1.36 ms with batches.
- **Status:** confirmed for one thread. The threaded times should be repeated on a quiet machine.
- **Fix:** Add the variant `one thread, no lock`, and say: "Threads pay off only when the work on a batch takes longer than producing it."
- **The advice also changes what happens on errors:** if the source raises in the middle of a batch, `batched` throws away the items it has already read. `iter_error.py`, a source that fails after 450 rows: 450 handled one by one, 400 with batches of 200. In both cases only one of the four threads sees the exception, and the others end as if the data were complete. The note mentions neither.

### 14. `worker-pools`: only processes were measured with batches

- **Where:** the table, where `InterpreterPoolExecutor` is 3.10× slower for tiny tasks and `ProcessPoolExecutor, chunksize=` 2.58× faster. The text says "make batches yourself" for threads and interpreters, without a number.
- **Problem:** The table makes processes look like the only choice for tiny tasks. With the batches that the note recommends, interpreters are at least level.
- **Evidence:** `handbatch.py`, 1,000 tasks of about 25 µs, default. Interpreters one by one: 83 and 96 ms. Interpreters with `batched(tasks, 62)`: 10.9 and 14.3 ms. Processes with `chunksize=62`: 14.3 and 15.0 ms. FT threads: 20.3 and 22.2 ms one by one, 10.6 and 11.2 ms in batches.
- **Status:** the direction is confirmed (6× and 1.9×). Interpreters against processes has to be measured alone.
- **Fix:** Add `InterpreterPoolExecutor, batched by hand` and `ThreadPoolExecutor, batched by hand`.
- **Also:** the tasks "of about 4 ms" took 83.3 / 16 = 5.2 ms, and GUIDE.md repeats "tasks of 4 ms".

## C. Smaller points

### 15. `stdlib-since-3.14`: "The JIT is the bigger lever there" contradicts the note it links to

- **Where:** "Your program spends its time in your own Python code. The [JIT](../choose-a-build/README.md) is the bigger lever there."
- **Problem:** `choose-a-build` says "leave the JIT off". On fifteen real jobs it made five faster and six slower.
- **Status:** confirmed by reading.
- **Fix:** "Your program spends its time in your own Python code. The upgrade changes little there."

### 16. `simple-queue`: 8.23× needs a queue that is never empty

- **Where:** "It moved 10,000 items between two threads 8.23× faster", and the same number in GUIDE.md.
- **Problem:** The producer puts items as fast as it can, so the consumer rarely waits. When the consumer waits for each item, waking the thread costs more than either queue.
- **Evidence:** `sq.py`. Stream: 5.3× and 6.0×. One item at a time, there and back: 8.5 against 5.3 µs (1.62×) and 11.9 against 12.3 µs (0.97×). FT: 2.24× and 0.63×.
- **Status:** confirmed that the large ratio disappears. The size of what remains is noise here.
- **Fix:** Add under "Don't use it when": "The consumer usually waits for the next item. Waking a thread takes 5 µs or more, and hides the difference." Add the case to `bench.py`.

### 17. `free-threaded-scaling`: `ThreadPoolExecutor()` picks a number of threads meant for waiting

- **Where:** the snippet `with ThreadPoolExecutor() as pool:`.
- **Problem:** The default is `min(32, os.process_cpu_count() + 4)` (`Lib/concurrent/futures/thread.py`, line 181). That is 8 threads on 4 CPUs, and at most 32 on a machine with 64. `InterpreterPoolExecutor` inherits it. The benchmark passes the number of threads, and the snippet doesn't.
- **Status:** confirmed from the source. The effect wasn't timed.
- **Fix:** `ThreadPoolExecutor(os.process_cpu_count())`, with a sentence on the limit of 32.

### 18. `stdlib-since-3.14`: the `RawIOBase.readall` row measures a call that programs don't make

- **Where:** "`io.RawIOBase.readall`: 1.21×".
- **Problem:** The benchmark calls `io.RawIOBase.readall(file)` on a `FileIO`, which has its own, faster `readall`. Code that uses `open(path, "rb", buffering=0).read()` gains nothing. Only raw stream classes that inherit the method do.
- **Evidence:** `readall.py`. `RawIOBase.readall`: 45.5 → 36.3 µs and 45.7 → 36.6 µs. `file.read()`: 7.6 → 8.1 µs and 7.6 → 8.0 µs.
- **Status:** confirmed.
- **Fix:** Add "(for raw stream classes of your own; `FileIO` has a faster method, which didn't change)", or drop the row.

## To measure on a quiet machine

- Four threads that make their own objects (finding 7), and one against four threads that count locally (finding 6).
- Interpreters and FT threads with batches made by hand (finding 14).
- The size where `SharedMemory` starts to win (finding 2).
- `free-threaded-scaling` has one workload, integers up to 1,023, which are never counted. `ft_scale.py` tried floats, dicts and word counts. Everything scaled only 1.4× to 1.9× on the busy machine, so it shows nothing. A case that builds containers would show whether garbage collection limits the scaling.

## Notes without findings

- `subprocess-wait`. Its claims agree with `Lib/subprocess.py` and with my runs on 3.14 and 3.15, including the one on `capture_output=True`.
- `choose-a-build`, apart from the missing ratio to default 3.15 named in finding 8.
- In GUIDE.md, the other items of "Changes that can surprise you" agree with the 3.15 documentation and source.

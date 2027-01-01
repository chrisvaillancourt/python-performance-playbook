# Cross-check, part A: GUIDE.md and the notes in functions, objects, interpreter, profiling, startup

I read all 27 notes of my part with their `guide.toml`, and the notes behind every row of GUIDE.md. I compared the numbers with the tables and with all runs in `runs/`. I ran the essential snippets on 3.15.3 and checked versions against the 3.15 docs source. My timings are short single-CPU checks, not pyperf runs. I changed nothing in the repository. Scripts are in `SCRATCH/cross/a`.

## GUIDE.md

My first findings are in `SCRATCH/cross/a/guide.md`. I read your correction of the page (commit 1b9dafe), and it is right.

What I found after writing that file is below. **Findings 1, 3 and 5 also change a row of the guide, so decide on them before the experiment.** In finding 2 the guide row is right as it stands. One claim from that file rests on the docs alone: that `profiling.sampling run` needs no root on Linux. I couldn't test it here.

## A. Makes a reader do the wrong thing

**1. functions/cache/README.md: "For that, write `rate = cache(load_rate)` in the function that the thread runs."**
- This fails with a thread pool, which the other notes recommend. There the function runs once for each task, so every task starts with an empty cache.
- Checked with 50 tasks, 2 threads and 10 different arguments: the cached function was computed 500 times. With a `threading.local()` filled by the pool's `initializer=` it was 20 times.
- Replace the sentence with:
> For that, write `rate = cache(load_rate)` in the function that the thread runs. In a thread pool that function runs once for each task, so there create the cache in the pool's `initializer=` and keep it in a `threading.local()`.
- In `guide.toml`, second row, "Do this" cell:
> "[A cache for each thread](README.md). In a pool, make it in the `initializer=` and keep it in a `threading.local()`"

**2. interpreter/pause-gc/README.md: "Never call `gc.freeze()` without `gc.collect()` before it", and the bullet "A server forks workers after loading. Freezing before the fork also keeps memory pages shared."**
- Together they send a forking server the way its own source advises against. The docs of `gc.freeze` give this recipe: `gc.disable()` early in the parent, `gc.freeze()` right before `fork()`, `gc.enable()` early in the child.
- The recipe has no `gc.collect()`, and its stated aim is to avoid "freed holes in memory pages in the parent process". That a collection makes such holes is my reading; the docs don't say it in those words.
- Replace "Never call `gc.freeze()` without `gc.collect()` before it." with:
> Except before a fork, never call `gc.freeze()` without `gc.collect()` before it.
- Replace the bullet with:
> - A server forks workers after loading. For this case the [documentation](https://docs.python.org/3.15/library/gc.html#gc.freeze) has another order, which keeps more memory shared: `gc.disable()` early in the parent, `gc.freeze()` right before the fork and without a collection, and `gc.enable()` early in each worker.

**3. interpreter/one-type-per-loop/README.md: "was about 2× faster once all of them were `float`".**
- The benchmark changes more than the data. `add_floats` also starts with `0.0` and multiplies by `2.0`, where `add_numbers` has `0` and `2`. A reader who follows "convert it once with `list(map(float, numbers))`" and leaves `* 2` in the loop gets less.
- Medians of five processes, default build:

| Data | Loop | Time |
|---|---|---|
| mixed | `* 2` | 200 µs |
| all float | `* 2` | 130 µs (1.5×) |
| all float | `* 2.0` | 99 µs (2.0×) |

- With the JIT the three were 159, 77 and 58 µs.
- Replace the sentence with:
> A loop that multiplied and added a mix of `int` and `float` was about 2× faster once everything in it was `float`: the list, the start value and the constant (`number * 2.0`, not `number * 2`). With only the list converted, it was about 1.5× faster in a separate check.
- In "Use it when", after "`list(map(float, numbers))`", add: ", and write the constants in the loop as floats too".
- In `guide.toml`, replace "Mixed numbers were about 2× faster once converted to `float`." with:
> "Mixed numbers were about 2× faster once they and the constants in the loop (`x * 2.0`, not `x * 2`) were `float`."

**4. interpreter/choose-a-build/README.md, "Use it when", free-threaded: "it splits into threads that need the same large data but change little of it".**
- This says that reading shared data is fine. concurrency/sharing-objects measured the opposite: four threads that read floats from one dict took 4.40× as long as one thread.
- Replace the first sentence of the bullet with:
> - Free-threaded: the work is CPU-bound Python, it splits into threads that need the same large data, and your extension modules support it. Reading the same floats or strings can make four threads slower than one, so check first [what threads can share](../../concurrency/sharing-objects/README.md).

**5. profiling/sampling-profiler/README.md: "Process pools need `--subprocesses`."**
- True, but the table in the terminal still shows only the main process, so the hot function is missing from it. The workers end up in binary files named `profile_PID.pstats`, and nothing says how to read them.
- Checked with a pool of two workers: the worker function appears 0 times in the terminal output. `python -m pstats` shows it in two of the four files; the other two belong to helper processes.
- Replace that sentence with:
> Process pools need `--subprocesses`. The table in the terminal then still shows only the main process. Each worker gets a file of its own, `profile_PID.pstats`, which `python -m pstats` opens. With `--flamegraph -o out.html` each gets an HTML file.
- In GUIDE.md, first row of "Measure first", replace "and `--subprocesses` for a process pool." with:
> and `--subprocesses` for a process pool. It writes each worker to its own `profile_PID.pstats`, which `python -m pstats` opens.

## B. Limited claims

**6. interpreter/pause-gc/README.md: the gains were measured at 50,000 records only, and they grow with the size.**
- One build of the same records in a fresh process:

| Records | GC on | `gc.disable()` alone | Whole sequence |
|---|---|---|---|
| 1,000,000 | 0.79 to 1.05 s | 0.16 to 0.24 s | 0.43 to 0.45 s |
| 50,000 | 15 to 22 ms | 8.5 to 12 ms | 16 to 20 ms |

- So at 50,000 the whole sequence gained nothing clear in a fresh process. Large loads are what the note is about, and there it undersells.
- After "3.2 to 3.6× on the free-threaded one." add:
> The more objects, the more it saves. In a separate check with a million records in a fresh process, the build took about 0.2 s in place of 0.8 s, and 0.43 s with the whole sequence below.
- A case with a million records in `bench.py` would be better than my numbers.

## C. Small things

**7. objects/enums/README.md, snippet: `status = BY_VALUE[text]  # instead of Status(text), in a hot loop. See below`.** `BY_VALUE` is never defined in the note, and "below" has only the remark about `KeyError`. Replace the line with:
```python
BY_VALUE = {status.value: status for status in Status}  # once
status = BY_VALUE[text]  # instead of Status(text), in a hot loop
```

**8. startup/interpreter-options/README.md, the two `RUN python -m compileall` lines.** `compileall` exits with 1 if a single file has a syntax error, which ends the Docker build. Checked: exit code 1 with one bad file, and 0 with `-x 'bad\.py'`. Add after the block:
> If one file has a syntax error, `compileall` ends with exit code 1, and that stops the build. Leave such files out with `-x`.

**9. io/timestamps/README.md, a sentence added after my first report: "Python refuses to compare the two."** That holds for `<`, which raises `TypeError`. `==` raises nothing and is `False`. Replace with:
> `<` between the two raises a `TypeError`, and `==` is always `False`.

## Checked and found right

- **functions:** calls, context-managers, dispatch, type-checks, compile-one-loop (I didn't rebuild the Cython, mypyc and cffi modules).
- **objects:** attribute-access, construction, copying, to-dict.
- **interpreter:** jit-real-programs, jit-slowdowns, stdlib-since-3.14.
- **profiling:** tracemalloc.
- **startup:** lazy-imports, lazy-imports-everywhere, find-slow-imports.

In the notes with findings, every other number and statement agreed with the tables and runs.

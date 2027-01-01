# Pick a pool by build and by task size

On the default build, use `ProcessPoolExecutor` or `InterpreterPoolExecutor` for CPU work. With four workers and 16 tasks of about 5 ms, processes were @@ratio: 16 tasks, "ProcessPoolExecutor"@@ faster than a loop and interpreters @@ratio: 16 tasks, "InterpreterPoolExecutor"@@. On the free-threaded build use `ThreadPoolExecutor`, which was @@ratio, FT: 16 tasks, "ThreadPoolExecutor"@@ faster than the slower loop of that build. In time, that is @@time, FT: 16 tasks, "ThreadPoolExecutor"@@ against @@time, default: 16 tasks, "InterpreterPoolExecutor"@@ with interpreters on the default build.

The size of a task decides whether a pool pays off. At 0.25 ms, handing out each task separately still gained @@ratio: 160 tasks, "ProcessPoolExecutor"@@ with processes and @@ratio: 160 tasks, "InterpreterPoolExecutor"@@ with interpreters. At 20 µs, processes were @@ratio: 1,000 tasks, "ProcessPoolExecutor"@@ slower than the loop and interpreters @@ratio: 1,000 tasks, "InterpreterPoolExecutor"@@. In groups of 62, the same tiny tasks ran @@ratio: 1,000 tasks, "ProcessPoolExecutor, chunksize="@@ faster than the loop with processes and @@ratio: 1,000 tasks, "InterpreterPoolExecutor, batched"@@ with interpreters.

```python
def score_all(rows):
    return [score(row) for row in rows]


if __name__ == "__main__":  # the workers import this file, and must not start a pool again
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(score, rows, chunksize=100))  # 100 rows in each message

    # Threads and interpreters ignore chunksize, so make the groups yourself.
    with InterpreterPoolExecutor(os.process_cpu_count()) as pool:
        groups = pool.map(score_all, batched(rows, 100))
        results = [result for group in groups for result in group]
```

`InterpreterPoolExecutor` (3.14) runs each worker in its own interpreter inside one process. Each has its own GIL, so they run in parallel on the default build too. Pass the number of workers. The default is four more than there are CPUs, and never more than 32.

Since Python 3.14, processes on Linux start with `forkserver`, not `fork`. A script that starts a pool without `if __name__ == "__main__":` now fails with `BrokenProcessPool`. Workers also don't inherit what the parent had in memory, so pass data as arguments or with `initializer=`.

## Use it when

- The work is pure Python and CPU-bound.
- Tasks take at least a quarter of a millisecond, or can be grouped until they do.

## Don't use it when

- The arguments or results are large. See [large arguments](../large-arguments/README.md).
- The work is waiting, not computing. Use threads or `asyncio`.
- You need interpreters, but a C extension you use can't be loaded in more than one. Processes work with any extension.
- You need interpreters, and the workers return an instance of a class that is defined in the main script. That raises `NotShareableError`. Move the class into a module of its own, or return a dict.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 tasks of about 20 µs | `loop, no pool` | 19.9 ms ±0%, baseline | 15.5 ms ±0%, baseline | 21.6 ms ±1%, baseline |
| 1,000 tasks of about 20 µs | `ThreadPoolExecutor` | 24.3 ms ±1%, 1.22× slower | 20.7 ms ±3%, 1.33× slower | 8.79 ms ±6%, 2.46× faster |
| 1,000 tasks of about 20 µs | `InterpreterPoolExecutor` | 61.6 ms ±1%, 3.10× slower | 64.8 ms ±2%, 4.18× slower | 41.6 ms ±6%, 1.92× slower |
| 1,000 tasks of about 20 µs | `ProcessPoolExecutor` | 122 ms ±6%, 6.11× slower | 120 ms ±8%, 7.75× slower | 34.9 ms ±9%, 1.62× slower |
| 1,000 tasks of about 20 µs | `ProcessPoolExecutor, chunksize=` | 7.71 ms ±6%, 2.58× faster | 6.52 ms ±5%, 2.38× faster | 8.23 ms ±5%, 2.63× faster |
| 160 tasks of about 0.25 ms | `loop, no pool` | 38.9 ms ±1%, baseline | 33.3 ms ±1%, baseline | 41.8 ms ±1%, baseline |
| 160 tasks of about 0.25 ms | `ThreadPoolExecutor` | 41.5 ms ±2%, 1.07× slower | 35.2 ms ±1%, 1.06× slower | 11.5 ms ±5%, 3.63× faster |
| 160 tasks of about 0.25 ms | `InterpreterPoolExecutor` | 16.1 ms ±5%, 2.41× faster | 15.6 ms ±3%, 2.13× faster | 15.6 ms ±5%, 2.68× faster |
| 160 tasks of about 0.25 ms | `ProcessPoolExecutor` | 25.2 ms ±5%, 1.55× faster | 23.5 ms ±6%, 1.42× faster | 19.9 ms ±4%, 2.10× faster |
| 160 tasks of about 0.25 ms | `ProcessPoolExecutor, chunksize=` | 13.1 ms ±6%, 2.97× faster | 11.5 ms ±5%, 2.91× faster | 14.6 ms ±5%, 2.86× faster |
| 16 tasks of about 4 ms | `loop, no pool` | 83.3 ms ±2%, baseline | 82.9 ms ±2%, baseline | 97.4 ms ±1%, baseline |
| 16 tasks of about 4 ms | `ThreadPoolExecutor` | 85.7 ms ±2%, within noise | 85.7 ms ±2%, 1.03× slower | 26 ms ±5%, 3.74× faster |
| 16 tasks of about 4 ms | `InterpreterPoolExecutor` | 23.3 ms ±5%, 3.58× faster | 22.1 ms ±3%, 3.75× faster | 25.7 ms ±6%, 3.79× faster |
| 16 tasks of about 4 ms | `ProcessPoolExecutor` | 25.6 ms ±8%, 3.26× faster | 24.9 ms ±4%, 3.33× faster | 30.2 ms ±6%, 3.23× faster |
| 16 tasks of about 4 ms | `ProcessPoolExecutor, chunksize=` | 24.5 ms ±5%, 3.41× faster | 25.4 ms ±10%, 3.27× faster | 29.5 ms ±7%, 3.31× faster |

The pools exist before the timing starts. Starting one costs more, so keep a pool and reuse it.

## Sources

- [`concurrent.futures`](https://docs.python.org/3.15/library/concurrent.futures.html)
- [`InterpreterPoolExecutor`](https://docs.python.org/3.15/library/concurrent.futures.html#interpreterpoolexecutor)
- [What's New in Python 3.14: `forkserver` is the default](https://docs.python.org/3.15/whatsnew/3.14.html#concurrent-futures)
- [`multiprocessing`: safe importing of main module](https://docs.python.org/3.15/library/multiprocessing.html#multiprocessing-safe-main-import)

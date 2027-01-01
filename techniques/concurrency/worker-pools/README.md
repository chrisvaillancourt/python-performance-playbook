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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 32 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 tasks of about 20 µs | `loop, no pool` | 22.1 ms ±15%, baseline | 17.8 ms ±18%, baseline | 23.4 ms ±13%, baseline |
| 1,000 tasks of about 20 µs | `ThreadPoolExecutor` | 32.7 ms ±12%, 1.48× slower | 23.3 ms ±8%, 1.31× slower | 10.1 ms ±10%, 2.31× faster |
| 1,000 tasks of about 20 µs | `InterpreterPoolExecutor` | 78.2 ms ±4%, 3.53× slower | 77.8 ms ±5%, 4.37× slower | 59.3 ms ±6%, 2.54× slower |
| 1,000 tasks of about 20 µs | `ProcessPoolExecutor` | 148 ms ±5%, 6.66× slower | 148 ms ±5%, 8.31× slower | 46.8 ms ±12%, 2.01× slower |
| 1,000 tasks of about 20 µs | `ThreadPoolExecutor, batched` | 26.6 ms ±11%, within noise | 19.5 ms ±9%, within noise | 9.48 ms ±14%, 2.46× faster |
| 1,000 tasks of about 20 µs | `InterpreterPoolExecutor, batched` | 9.52 ms ±12%, 2.33× faster | 8.94 ms ±16%, 1.99× faster | 7.4 ms ±8%, 3.16× faster |
| 1,000 tasks of about 20 µs | `ProcessPoolExecutor, chunksize=` | 9.98 ms ±13%, 2.22× faster | 8.44 ms ±11%, 2.11× faster | 10.3 ms ±12%, 2.26× faster |
| 160 tasks of about 0.25 ms | `loop, no pool` | 45.3 ms ±20%, baseline | 37.2 ms ±15%, baseline | 45.8 ms ±10%, baseline |
| 160 tasks of about 0.25 ms | `ThreadPoolExecutor` | 62.3 ms ±14%, within noise | 43 ms ±10%, within noise | 17 ms ±17%, 2.69× faster |
| 160 tasks of about 0.25 ms | `InterpreterPoolExecutor` | 28 ms ±8%, 1.62× faster | 21.9 ms ±12%, 1.70× faster | 18.9 ms ±12%, 2.42× faster |
| 160 tasks of about 0.25 ms | `ProcessPoolExecutor` | 40.5 ms ±9%, within noise | 26.1 ms ±14%, 1.42× faster | 25.5 ms ±10%, 1.80× faster |
| 160 tasks of about 0.25 ms | `InterpreterPoolExecutor, batched` | 19.7 ms ±11%, 2.30× faster | 16.4 ms ±15%, 2.27× faster | 20.9 ms ±14%, 2.19× faster |
| 160 tasks of about 0.25 ms | `ProcessPoolExecutor, chunksize=` | 21.3 ms ±8%, 2.13× faster | 15.4 ms ±14%, 2.41× faster | 21 ms ±14%, 2.18× faster |
| 16 tasks of about 5 ms | `loop, no pool` | 90.1 ms ±5%, baseline | 88.7 ms ±9%, baseline | 113 ms ±20%, baseline |
| 16 tasks of about 5 ms | `ThreadPoolExecutor` | 107 ms ±15%, within noise | 91.2 ms ±5%, within noise | 49.4 ms ±8%, 2.28× faster |
| 16 tasks of about 5 ms | `InterpreterPoolExecutor` | 43.6 ms ±7%, 2.07× faster | 28.2 ms ±18%, 3.15× faster | 47.8 ms ±10%, 2.36× faster |
| 16 tasks of about 5 ms | `ProcessPoolExecutor` | 41.7 ms ±10%, 2.16× faster | 32.2 ms ±15%, 2.76× faster | 44.4 ms ±16%, 2.54× faster |

The pools exist before the timing starts. Starting one costs more, so keep a pool and reuse it.

## Sources

- [`concurrent.futures`](https://docs.python.org/3.15/library/concurrent.futures.html)
- [`InterpreterPoolExecutor`](https://docs.python.org/3.15/library/concurrent.futures.html#interpreterpoolexecutor)
- [What's New in Python 3.14: `forkserver` is the default](https://docs.python.org/3.15/whatsnew/3.14.html#concurrent-futures)
- [`multiprocessing`: safe importing of main module](https://docs.python.org/3.15/library/multiprocessing.html#multiprocessing-safe-main-import)

# Pick a pool by build and by task size

On the default build, use `ProcessPoolExecutor` or `InterpreterPoolExecutor` for CPU work. With four workers and 16 tasks of about 5 ms, both were 2.1 to 3.6× faster than a loop, depending on how busy the shared machine was. On the free-threaded build use `ThreadPoolExecutor`. It was about as fast, 2.3 to 3.7× faster than a loop there.

The size of a task decides whether a pool pays off. At 20 µs, handing out each task separately made processes 6.1 to 6.8× slower than the loop and interpreters 3.1 to 3.5×. In groups of 62, the same tasks ran 2.2 to 3.3× faster than the loop with both. Even at 0.25 ms groups were better: with single tasks, interpreters were 1.6 to 2.4× faster than the loop, and processes at most 1.55×. In groups of ten, both were 2.1 to 3.1× faster.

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
- Tasks take a few milliseconds, or can be grouped until they do.

## Don't use it when

- The arguments or results are large. See [large arguments](../large-arguments/README.md).
- The work is waiting, not computing. Use threads or `asyncio`.
- You need interpreters, but a C extension you use can't be loaded in more than one. Processes work with any extension.
- You need interpreters, and the workers return an instance of a class that is defined in the main script. That raises `NotShareableError`. Move the class into a module of its own, or return a dict.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 22 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 tasks of about 20 µs | `loop, no pool` | 21 ms ±1%, baseline | 16.4 ms ±1%, baseline | 22.6 ms ±0%, baseline |
| 1,000 tasks of about 20 µs | `ThreadPoolExecutor` | 28.4 ms ±6%, 1.35× slower | 22 ms ±5%, 1.34× slower | 10.3 ms ±13%, 2.21× faster |
| 1,000 tasks of about 20 µs | `InterpreterPoolExecutor` | 74.2 ms ±3%, 3.53× slower | 72.8 ms ±3%, 4.43× slower | 57.8 ms ±8%, 2.55× slower |
| 1,000 tasks of about 20 µs | `ProcessPoolExecutor` | 142 ms ±2%, 6.75× slower | 135 ms ±3%, 8.22× slower | 39.5 ms ±12%, 1.75× slower |
| 1,000 tasks of about 20 µs | `ThreadPoolExecutor, batched` | 22.3 ms ±3%, 1.06× slower | 17.8 ms ±4%, 1.08× slower | 9.32 ms ±16%, 2.43× faster |
| 1,000 tasks of about 20 µs | `InterpreterPoolExecutor, batched` | 6.45 ms ±3%, 3.26× faster | 7.26 ms ±15%, 2.26× faster | 7.99 ms ±16%, 2.83× faster |
| 1,000 tasks of about 20 µs | `ProcessPoolExecutor, chunksize=` | 9 ms ±10%, 2.34× faster | 7.23 ms ±8%, 2.27× faster | 9.18 ms ±8%, 2.47× faster |
| 160 tasks of about 0.25 ms | `loop, no pool` | 41.4 ms ±3%, baseline | 35.2 ms ±2%, baseline | 44.4 ms ±0%, baseline |
| 160 tasks of about 0.25 ms | `ThreadPoolExecutor` | 47.8 ms ±9%, 1.15× slower | 38.7 ms ±5%, 1.10× slower | 13.7 ms ±18%, 3.23× faster |
| 160 tasks of about 0.25 ms | `InterpreterPoolExecutor` | 18.8 ms ±7%, 2.20× faster | 17.9 ms ±7%, 1.96× faster | 18.1 ms ±10%, 2.46× faster |
| 160 tasks of about 0.25 ms | `ProcessPoolExecutor` | 29.7 ms ±7%, 1.39× faster | 25.7 ms ±7%, 1.37× faster | 23.1 ms ±10%, 1.92× faster |
| 160 tasks of about 0.25 ms | `InterpreterPoolExecutor, batched` | 13.6 ms ±13%, 3.06× faster | 12.5 ms ±13%, 2.82× faster | 16.1 ms ±21%, 2.75× faster |
| 160 tasks of about 0.25 ms | `ProcessPoolExecutor, chunksize=` | 16.7 ms ±14%, 2.48× faster | 14.1 ms ±10%, 2.49× faster | 16.9 ms ±13%, 2.63× faster |
| 16 tasks of about 5 ms | `loop, no pool` | 88.1 ms ±4%, baseline | 86.1 ms ±1%, baseline | 104 ms ±2%, baseline |
| 16 tasks of about 5 ms | `ThreadPoolExecutor` | 92.4 ms ±4%, within noise | 91.6 ms ±5%, within noise | 31.7 ms ±22%, 3.27× faster |
| 16 tasks of about 5 ms | `InterpreterPoolExecutor` | 25.5 ms ±13%, 3.46× faster | 27.2 ms ±18%, 3.17× faster | 30.2 ms ±16%, 3.43× faster |
| 16 tasks of about 5 ms | `ProcessPoolExecutor` | 28.4 ms ±13%, 3.10× faster | 29 ms ±16%, 2.97× faster | 35.2 ms ±13%, 2.94× faster |

The pools exist before the timing starts. Starting one costs more, so keep a pool and reuse it. The ranges in the text include two other runs: one of the same day on a busier machine, where the pools gained least, and one of 30 December, where they gained most.

## Sources

- [`concurrent.futures`](https://docs.python.org/3.15/library/concurrent.futures.html)
- [`InterpreterPoolExecutor`](https://docs.python.org/3.15/library/concurrent.futures.html#interpreterpoolexecutor)
- [What's New in Python 3.14: `forkserver` is the default](https://docs.python.org/3.15/whatsnew/3.14.html#concurrent-futures)
- [`multiprocessing`: safe importing of main module](https://docs.python.org/3.15/library/multiprocessing.html#multiprocessing-safe-main-import)

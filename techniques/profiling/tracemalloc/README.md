# Find memory with `tracemalloc`, but don't time anything under it

`tracemalloc` records where each block of memory was allocated. That is the tool for "what is using all this memory", and it is expensive: building 20,000 records was 9.72× slower with it on, and 73.5× slower when it kept 25 frames for each allocation.

```python
import tracemalloc

tracemalloc.start()
before = tracemalloc.take_snapshot()
run()
after = tracemalloc.take_snapshot()
for line in after.compare_to(before, "lineno")[:10]:
    print(line)

current, peak = tracemalloc.get_traced_memory()
```

## Use it when

- Memory grows and you don't know where, or you compare the peak memory of two versions. The memory tables in this repository come from `get_traced_memory()`.

## Don't use it when

- You measure speed in the same run.
- The memory belongs to a C library that doesn't use Python's allocators. It doesn't show up here. Compare with the size of the process.
- You only want the size of the process. Read `VmRSS` in `/proc/self/status`, or `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` for the peak.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `off` | 5.11 ms ±2% | baseline |
| default | `tracemalloc.start()` | 49.7 ms ±5% | 9.72× slower |
| default | `tracemalloc.start(25)` | 375 ms ±1% | 73.45× slower |
| default + JIT | `off` | 5.02 ms ±2% | baseline |
| default + JIT | `tracemalloc.start()` | 52.3 ms ±3% | 10.40× slower |
| default + JIT | `tracemalloc.start(25)` | 374 ms ±1% | 74.50× slower |
| free-threaded | `off` | 6.59 ms ±2% | baseline |
| free-threaded | `tracemalloc.start()` | 52.5 ms ±1% | 7.97× slower |
| free-threaded | `tracemalloc.start(25)` | 420 ms ±1% | 63.71× slower |

## Sources

- [`tracemalloc`](https://docs.python.org/3.15/library/tracemalloc.html)

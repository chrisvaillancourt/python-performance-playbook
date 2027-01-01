# Find memory with `tracemalloc`, but don't time anything under it

`tracemalloc` records where each block of memory was allocated. It is expensive: building 20,000 records was @@ratio: tracemalloc.start()@@ slower with it on. With up to 25 frames for each allocation it was @@ratio: tracemalloc.start(25)@@ slower, and @@ratio: tracemalloc.start(25), 30 calls deep@@ below 30 nested calls.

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

If you can install a package, try [memray](https://github.com/bloomberg/memray) first. It also sees what C libraries allocate, and it can attach to a running process. It doesn't run on Windows.

## Use it when

- Memory grows and you don't know where, or you compare the peak memory of two versions. The memory tables in this repository come from `get_traced_memory()`.

## Don't use it when

- You measure speed in the same run.
- The memory belongs to a C library that doesn't use Python's allocators. It doesn't show up here.
- You only want the size of the process. On Linux, read `VmRSS` in `/proc/self/status`, or `VmHWM` for the peak. `ru_maxrss` from `resource` can be wrong: in a process that another program started, it begins with the peak of that program.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 12 timings varies by more than 10%.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `off` | 7.25 ms ±3% | baseline |
| default | `tracemalloc.start()` | 54 ms ±3% | 7.44× slower |
| default | `tracemalloc.start(25)` | 163 ms ±2% | 22.54× slower |
| default | `tracemalloc.start(25), 30 calls deep` | 406 ms ±4% | 55.98× slower |
| default + JIT | `off` | 6.59 ms ±4% | baseline |
| default + JIT | `tracemalloc.start()` | 52 ms ±3% | 7.89× slower |
| default + JIT | `tracemalloc.start(25)` | 162 ms ±2% | 24.62× slower |
| default + JIT | `tracemalloc.start(25), 30 calls deep` | 422 ms ±12% | 64.07× slower |
| free-threaded | `off` | 8.76 ms ±5% | baseline |
| free-threaded | `tracemalloc.start()` | 57.3 ms ±4% | 6.54× slower |
| free-threaded | `tracemalloc.start(25)` | 172 ms ±3% | 19.69× slower |
| free-threaded | `tracemalloc.start(25), 30 calls deep` | 416 ms ±4% | 47.48× slower |

[child_peak.py](child_peak.py) shows the effect on `ru_maxrss`.

## Sources

- [`tracemalloc`](https://docs.python.org/3.15/library/tracemalloc.html)
- [memray](https://bloomberg.github.io/memray/)

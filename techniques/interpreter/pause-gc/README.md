# Pause garbage collection while building a large structure

Creating many containers that all survive makes the garbage collector scan them again and again and find nothing. Turning it off while building 50,000 small records made the build 1.81× faster on the default build and 3.08× faster on the free-threaded one.

```python
import gc

gc.disable()
try:
    records = load_everything()
finally:
    gc.enable()
gc.freeze()  # optional: leave what is alive now out of every later collection
```

`gc.freeze()` helps the rest of a long-running process. With 500,000 lists alive, a full collection took 13.3 ms, and 1.99 ms after freezing them (6.65× faster).

Objects without reference cycles are freed as usual while the collector is off.

If you tuned the collector for 3.14, look again. Python 3.14.0 to 3.14.4 had an incremental collector, and 3.14.5 and 3.15 went back to the generational one from 3.13.

## Use it when

- A program loads a large dataset, index or configuration at startup and keeps it.
- `gc.get_stats()` shows that collections take a real share of the run time. Since 3.15 each generation has a `duration` in seconds.
- A server forks workers after loading. Freezing before the fork also keeps memory pages shared.

## Don't use it when

- The code creates reference cycles as it runs, such as exceptions that hold their own traceback or trees with parent links. Memory grows until you turn the collector back on.
- You would turn it off for the whole process without watching memory.
- You would freeze objects that should be freed later as part of a cycle. Frozen cycles are never collected.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| build 50,000 records | `gc on` | 10.4 ms ±3%, baseline | 10.3 ms ±3%, baseline | 13.4 ms ±1%, baseline |
| build 50,000 records | `gc.disable()` | 5.75 ms ±2%, 1.81× faster | 5.58 ms ±1%, 1.85× faster | 4.33 ms ±1%, 3.08× faster |
| collect with 500,000 live lists | `gc.collect()` | 13.3 ms ±2%, baseline | 13.4 ms ±3%, baseline | 7.84 ms ±3%, baseline |
| collect with 500,000 live lists | `after gc.freeze()` | 1.99 ms ±6%, 6.65× faster | 2.06 ms ±5%, 6.51× faster | 5.29 ms ±1%, 1.48× faster |

## Sources

- [`gc.freeze`](https://docs.python.org/3.15/library/gc.html#gc.freeze) and [`gc.get_stats`](https://docs.python.org/3.15/library/gc.html#gc.get_stats)
- [What's New in Python 3.15: `gc`](https://docs.python.org/3.15/whatsnew/3.15.html#gc)

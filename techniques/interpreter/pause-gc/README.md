# Pause garbage collection while building a large structure

Creating many containers that all survive makes the garbage collector scan them again and again and find nothing. Turning it off while building 50,000 small records made the build @@ratio, default: build, "gc.disable()"@@ faster on the default build and @@ratio, FT: build, "gc.disable()"@@ faster on the free-threaded one.

A real loader gains less, because it has more to do than create containers. `json.loads` of 50,000 records was @@ratio, default: json.loads 50,000, "gc.disable()"@@ and @@ratio, FT: the same@@ faster. With the collection at the end, which the code below needs, @@ratio, default: json.loads 50,000, "gc.disable(), then collect and freeze"@@ and @@ratio, FT: the same@@ remained. For 1,000 records it was @@ratio or "within noise", default: json.loads 1,000, "gc.disable(), then collect and freeze"@@.

```python
import gc

gc.disable()
try:
    records = load_everything()
finally:
    gc.enable()
gc.collect()  # frees the reference cycles that the load left behind
gc.freeze()  # leaves what is alive now out of every later collection
```

Never call `gc.freeze()` without `gc.collect()` before it. What is frozen is never collected, and that includes the garbage of the load. A program that ends soon needs neither of them.

`gc.freeze()` helps the rest of a long-running process. With 500,000 lists alive, a full collection took @@time, default: collect, "gc.collect()"@@, and @@time, default: collect, "after gc.freeze()"@@ after freezing them (@@ratio, default: collect, "after gc.freeze()"@@ faster).

Objects without reference cycles are freed as usual while the collector is off.

If you tuned the collector for 3.14, look again. Python 3.14.0 to 3.14.4 had an incremental collector, and 3.14.5 and 3.15 went back to the generational one from 3.13.

## Use it when

- A program loads a large dataset, index or configuration at startup and keeps it.
- `gc.get_stats()` shows that collections take a real share of the run time. Since 3.15 each generation has a `duration` in seconds.
- A server forks workers after loading. Freezing before the fork also keeps memory pages shared.

## Don't use it when

- The code creates many reference cycles as it runs, such as exceptions that hold their own traceback or trees with parent links. Memory grows until you turn the collector back on.
- You would turn it off for the whole process without watching memory.
- You would freeze objects that should be freed later as part of a cycle.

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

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 26 of 33 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| build 50,000 records | `gc on` | 12.6 ms ±14%, baseline | 14.5 ms ±26%, baseline | 21.6 ms ±18%, baseline |
| build 50,000 records | `gc.disable()` | 6.16 ms ±2%, 2.05× faster | 6.59 ms ±14%, 2.20× faster | 5.99 ms ±16%, 3.60× faster |
| build 50,000 records | `gc.disable(), then collect and freeze` | 9.65 ms ±2%, 1.31× faster | 11.3 ms ±15%, within noise | 9.09 ms ±8%, 2.38× faster |
| json.loads, 50,000 records | `gc on` | 28.4 ms ±7%, baseline | 32.9 ms ±16%, baseline | 41.8 ms ±16%, baseline |
| json.loads, 50,000 records | `gc.disable()` | 23.8 ms ±19%, within noise | 25.1 ms ±16%, within noise | 29.3 ms ±20%, within noise |
| json.loads, 50,000 records | `gc.disable(), then collect and freeze` | 26.5 ms ±8%, within noise | 31.1 ms ±21%, within noise | 42.3 ms ±21%, within noise |
| json.loads, 1,000 records | `gc on` | 373 µs ±23%, baseline | 350 µs ±22%, baseline | 536 µs ±21%, baseline |
| json.loads, 1,000 records | `gc.disable()` | 419 µs ±23%, within noise | 317 µs ±16%, within noise | 504 µs ±23%, within noise |
| json.loads, 1,000 records | `gc.disable(), then collect and freeze` | 356 µs ±4%, within noise | 377 µs ±14%, within noise | 1.41 ms ±11%, 2.62× slower |
| collect with 500,000 live lists | `gc.collect()` | 17.6 ms ±8%, baseline | 20.4 ms ±17%, baseline | 18.6 ms ±24%, baseline |
| collect with 500,000 live lists | `after gc.freeze()` | 2.76 ms ±36%, 6.36× faster | 3.88 ms ±55%, 5.26× faster | 6.99 ms ±25%, 2.66× faster |

## Sources

- [`gc.freeze`](https://docs.python.org/3.15/library/gc.html#gc.freeze) and [`gc.get_stats`](https://docs.python.org/3.15/library/gc.html#gc.get_stats)
- [What's New in Python 3.15: `gc`](https://docs.python.org/3.15/whatsnew/3.15.html#gc)

# Use threads for CPU work on the free-threaded build

On the free-threaded build, four threads finished a pure Python job @@ratio, FT: calculate, "4 threads"@@ faster than one, and two threads @@ratio, FT: calculate, "2 threads"@@. Against one thread on the default build, which is faster, four threads still won by @@calculate: default time of "1 thread" / FT time of "4 threads"@@. On the default build threads didn't help at all, because only one of them can run Python at a time.

```sh
uv run -p 3.15t app.py                                      # free-threaded build
python -c "import sys; print(sys._is_gil_enabled())"        # False means threads run in parallel
```

```python
with ThreadPoolExecutor(os.process_cpu_count()) as pool:  # no pickling, no copies, unlike processes
    results = list(pool.map(work, chunks))
```

Pass the number of threads. The default is four more than there are CPUs, and never more than 32.

The garbage collector [stops all threads](https://peps.python.org/pep-0703/#stop-the-world) while it looks for garbage. Building dicts and lists was @@ratio, FT: build, "4 threads"@@ faster with four threads, and @@build, FT: "1 thread, gc.disable()" / "4 threads, gc.disable()"@@ with the collector [paused](../../interpreter/pause-gc/README.md).

One thread on this build is slower than on the default build. See [choosing a build](../../interpreter/choose-a-build/README.md) for how much. The threads must also leave each other's data alone. See [shared state](../shared-state/README.md).

## Use it when

- CPU-bound Python work splits into independent parts that need the same large data, or data that can't be pickled. Otherwise [processes or interpreters](../worker-pools/README.md) on the default build are about as fast.

## Don't use it when

- The work is mostly waiting for the network or disk. Threads and `asyncio` do that well on the default build.
- An extension module you need doesn't support free threading. Importing it turns the GIL on again, with a warning. Check `sys._is_gil_enabled()` after all imports.
- Most of the time is spent inside C code that already releases the GIL, such as compression, hashing or NumPy.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `1 thread` | 13.3 ms ±1% | baseline |
| default | `2 threads` | 13.4 ms ±1% | 1.01× slower |
| default | `4 threads` | 13.8 ms ±2% | 1.04× slower |
| default + JIT | `1 thread` | 11.2 ms ±1% | baseline |
| default + JIT | `2 threads` | 11.4 ms ±3% | within noise |
| default + JIT | `4 threads` | 11.4 ms ±1% | within noise |
| free-threaded | `1 thread` | 14.1 ms ±1% | baseline |
| free-threaded | `2 threads` | 7.38 ms ±2% | 1.92× faster |
| free-threaded | `4 threads` | 4.18 ms ±7% | 3.38× faster |

The machine has four virtual CPUs, so this says nothing about more than four threads.

## Sources

- [Python support for free threading](https://docs.python.org/3.15/howto/free-threading-python.html)
- [PEP 703: garbage collection](https://peps.python.org/pep-0703/#garbage-collection-cycle-collection)
- [PEP 779, Criteria for supported status for free-threaded Python](https://peps.python.org/pep-0779/)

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 5 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| calculate with small integers | `1 thread` | 14.9 ms ±7%, baseline | 11.9 ms ±5%, baseline | 15.8 ms ±5%, baseline |
| calculate with small integers | `2 threads` | 15.8 ms ±12%, within noise | 13.3 ms ±10%, within noise | 10.9 ms ±18%, 1.45× faster |
| calculate with small integers | `4 threads` | 15.8 ms ±7%, within noise | 15.2 ms ±12%, 1.27× slower | 8.01 ms ±10%, 1.97× faster |
| build 40,000 dicts and lists | `1 thread` | 10.5 ms ±7%, baseline | 10.6 ms ±9%, baseline | 13.1 ms ±5%, baseline |
| build 40,000 dicts and lists | `2 threads` | 8.09 ms ±9%, 1.30× faster | 7.99 ms ±7%, 1.33× faster | 12.2 ms ±6%, within noise |
| build 40,000 dicts and lists | `4 threads` | 8.03 ms ±9%, 1.31× faster | 7.89 ms ±7%, 1.34× faster | 10.6 ms ±6%, 1.23× faster |
| build 40,000 dicts and lists | `1 thread, gc.disable()` | 6.03 ms ±6%, 1.75× faster | 5.88 ms ±6%, 1.80× faster | 4.47 ms ±5%, 2.92× faster |
| build 40,000 dicts and lists | `4 threads, gc.disable()` | 5.5 ms ±8%, 1.92× faster | 4.85 ms ±12%, 2.18× faster | 2.37 ms ±12%, 5.50× faster |

The machine has four virtual CPUs, so this says nothing about more than four threads.

## Sources

- [Python support for free threading](https://docs.python.org/3.15/howto/free-threading-python.html)
- [PEP 703: garbage collection](https://peps.python.org/pep-0703/#garbage-collection-cycle-collection)
- [PEP 779, Criteria for supported status for free-threaded Python](https://peps.python.org/pep-0779/)

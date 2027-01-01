# Use threads for CPU work on the free-threaded build

On the free-threaded build, four threads finished a pure Python job 2 to 2.4× faster than one, and two threads about 1.5×. That depends on how busy the shared machine is: an earlier run reached 3.38× with four. Against one thread on the default build, which is a little faster, four threads won by about 2×. On the default build they didn't help with this job, because only one of them can run Python at a time.

```sh
uv run -p 3.15t app.py                                      # free-threaded build
python -c "import sys; print(sys._is_gil_enabled())"        # False means threads run in parallel
```

```python
with ThreadPoolExecutor(os.process_cpu_count()) as pool:  # no pickling, no copies, unlike processes
    results = list(pool.map(work, chunks))
```

Pass the number of threads. The default is four more than there are CPUs, and never more than 32.

**Code that creates many containers** gains little or nothing, because the garbage collector [stops all threads](https://peps.python.org/pep-0703/#stop-the-world) while it looks for garbage. Four threads built 40,000 dicts and lists @@free-threaded: build 40,000 dicts and lists / 4 threads@@ faster than one thread that made a single list of them. But that comes from the four shorter lists, not from the threads. One thread that built the same four lists one after another was @@free-threaded: build 40,000 dicts and lists / 1 thread, the same four parts@@ faster, so it beat the four threads. [Pausing the collector](../../interpreter/pause-gc/README.md) helps: one thread became @@free-threaded: build 40,000 dicts and lists / 1 thread, gc.disable()@@ faster, and four threads @@free-threaded: build 40,000 dicts and lists / 4 threads, gc.disable()@@.

One thread on this build is slower than on the default build. See [choosing a build](../../interpreter/choose-a-build/README.md) for how much. The threads must also leave each other's data alone. See [shared state](../shared-state/README.md).

## Use it when

- CPU-bound Python work splits into independent parts that need the same large data, or data that can't be pickled. Otherwise [processes or interpreters](../worker-pools/README.md) on the default build are about as fast.

## Don't use it when

- The work is mostly waiting for the network or disk. Threads and `asyncio` do that well on the default build.
- An extension module you need doesn't support free threading. Importing it turns the GIL on again, with a warning. Check `sys._is_gil_enabled()` after all imports.
- Most of the time is spent inside C code that releases the GIL, such as compression or hashing of large blocks. That runs in parallel on the default build too: with `zlib.compress`, four threads were @@default: compress four blocks with zlib / 4 threads@@ faster than one.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 33 timings varies by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| calculate with small integers | `1 thread` | 14 ms ±0%, baseline | 11.3 ms ±1%, baseline | 15.2 ms ±1%, baseline |
| calculate with small integers | `2 threads` | 14.3 ms ±1%, 1.02× slower | 11.1 ms ±2%, within noise | 8.21 ms ±6%, 1.85× faster |
| calculate with small integers | `4 threads` | 14.3 ms ±1%, 1.02× slower | 11.2 ms ±2%, within noise | 4.77 ms ±17%, 3.18× faster |
| build 40,000 dicts and lists | `1 thread` | 9.4 ms ±4%, baseline | 8.87 ms ±4%, baseline | 12.4 ms ±7%, baseline |
| build 40,000 dicts and lists | `1 thread, the same four parts` | 6.29 ms ±2%, 1.49× faster | 6.22 ms ±3%, 1.43× faster | 11.3 ms ±1%, 1.10× faster |
| build 40,000 dicts and lists | `2 threads` | 7.58 ms ±6%, 1.24× faster | 7.08 ms ±4%, 1.25× faster | 10.6 ms ±3%, 1.17× faster |
| build 40,000 dicts and lists | `4 threads` | 6.66 ms ±2%, 1.41× faster | 6.52 ms ±3%, 1.36× faster | 9.81 ms ±2%, 1.27× faster |
| build 40,000 dicts and lists | `1 thread, gc.disable()` | 5.37 ms ±3%, 1.75× faster | 5.58 ms ±4%, 1.59× faster | 4.14 ms ±1%, 3.00× faster |
| build 40,000 dicts and lists | `4 threads, gc.disable()` | 4.07 ms ±2%, 2.31× faster | 3.99 ms ±1%, 2.22× faster | 1.71 ms ±2%, 7.25× faster |
| compress four blocks with zlib | `1 thread` | 20 ms ±0%, baseline | 19.6 ms ±1%, baseline | 20.1 ms ±1%, baseline |
| compress four blocks with zlib | `4 threads` | 5.58 ms ±2%, 3.58× faster | 5.6 ms ±2%, 3.50× faster | 5.78 ms ±3%, 3.47× faster |

The default build also gains in the second case, for the same reason: shorter lists leave the collector less to look through. A block for `zlib` has 270 kB.

The machine has four virtual CPUs, so this says nothing about more than four threads.

## Sources

- [Python support for free threading](https://docs.python.org/3.15/howto/free-threading-python.html)
- [PEP 703: garbage collection](https://peps.python.org/pep-0703/#garbage-collection-cycle-collection)
- [PEP 779, Criteria for supported status for free-threaded Python](https://peps.python.org/pep-0779/)

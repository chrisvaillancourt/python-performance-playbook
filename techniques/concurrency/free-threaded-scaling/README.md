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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| calculate with small integers | `1 thread` | 14.2 ms ±1%, baseline | 11.4 ms ±1%, baseline | 15.4 ms ±3%, baseline |
| calculate with small integers | `2 threads` | 14.8 ms ±5%, within noise | 11.5 ms ±1%, within noise | 9.63 ms ±18%, 1.60× faster |
| calculate with small integers | `4 threads` | 14.8 ms ±3%, within noise | 12 ms ±6%, within noise | 6.29 ms ±23%, 2.44× faster |
| build 40,000 dicts and lists | `1 thread` | 10.3 ms ±5%, baseline | 10.1 ms ±6%, baseline | 12.9 ms ±12%, baseline |
| build 40,000 dicts and lists | `2 threads` | 7.98 ms ±7%, 1.28× faster | 7.69 ms ±6%, 1.31× faster | 11.6 ms ±8%, within noise |
| build 40,000 dicts and lists | `4 threads` | 6.94 ms ±3%, 1.48× faster | 6.9 ms ±5%, 1.46× faster | 10.5 ms ±5%, 1.23× faster |
| build 40,000 dicts and lists | `1 thread, gc.disable()` | 5.64 ms ±4%, 1.82× faster | 5.56 ms ±4%, 1.81× faster | 4.41 ms ±5%, 2.92× faster |
| build 40,000 dicts and lists | `4 threads, gc.disable()` | 4.09 ms ±1%, 2.51× faster | 4.13 ms ±5%, 2.44× faster | 1.99 ms ±13%, 6.46× faster |

The default build also gains in the second case, for the same reason: shorter lists leave the collector less to look through. A block for `zlib` has 270 kB.

The machine has four virtual CPUs, so this says nothing about more than four threads.

## Sources

- [Python support for free threading](https://docs.python.org/3.15/howto/free-threading-python.html)
- [PEP 703: garbage collection](https://peps.python.org/pep-0703/#garbage-collection-cycle-collection)
- [PEP 779, Criteria for supported status for free-threaded Python](https://peps.python.org/pep-0779/)

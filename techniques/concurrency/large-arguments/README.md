# Don't pickle large data to reach a worker

Sending `bytes` to a process pickles them and pushes them through a pipe. For 16 MiB that took @@time: 16 MiB, one byte, "process, bytes"@@. Through shared memory it took @@time: 16 MiB, one byte, "process, new SharedMemory"@@, or @@time: 16 MiB, one byte, "process, SharedMemory used again"@@ when the segment was there already. A `memoryview` reached an interpreter in the same process in @@time: 16 MiB, one byte, "interpreter, memoryview"@@, because it isn't copied at all.

That is only the time to hand the data over. With a worker that read all 16 MiB for a checksum, shared memory made the whole step @@ratio: reads it all, "process, new SharedMemory"@@ faster, and a `memoryview` @@ratio: reads it all, "interpreter, memoryview"@@.

For small data, pickling wins. At 100 KB a new segment was @@ratio: 100 KB, "process, new SharedMemory"@@ slower, and at 1 MiB @@ratio or "no faster": 1 MiB, "process, new SharedMemory"@@.

```python
thread_pool.submit(parse, data)  # just pass the object
interpreter_pool.submit(parse, memoryview(data))  # shares the buffer

# Processes: pass the name and the size of shared memory
memory = SharedMemory(create=True, size=len(data))
try:
    memory.buf[: len(data)] = data
    result = process_pool.submit(parse_shared, memory.name, len(data)).result()
finally:
    memory.close()
    memory.unlink()  # otherwise it stays in memory until the program ends
```

The worker opens it with `SharedMemory(name)` and reads `buf[:size]`, because a segment can be larger than you asked for. A process that `multiprocessing` didn't start also needs `track=False` (3.13), or the segment is deleted when it ends.

## Use it when

- Arguments or results support the buffer protocol, like bytes and arrays. For processes, they are also larger than about @@size from which "process, new SharedMemory" wins@@.

## Don't use it when

- The worker can read the data itself.
- The data is made of Python objects. It has to be pickled, or shared between threads.
- Someone writes to a buffer while others read it. That needs a lock, or a segment for each task.
- `/dev/shm` is small, as in many containers. Writing past its limit kills the process with a bus error.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `process, bytes argument` | 12.7 ms ±2% | baseline |
| default | `process, SharedMemory` | 5.81 ms ±2% | 2.19× faster |
| default | `interpreter, bytes argument` | 1.27 ms ±1% | 10.03× faster |
| default | `interpreter, memoryview argument` | 62.7 µs ±2% | 203.28× faster |
| default | `thread, bytes argument` | 32.4 µs ±2% | 393.50× faster |
| default + JIT | `process, bytes argument` | 12.9 ms ±3% | baseline |
| default + JIT | `process, SharedMemory` | 5.82 ms ±2% | 2.22× faster |
| default + JIT | `interpreter, bytes argument` | 1.27 ms ±1% | 10.15× faster |
| default + JIT | `interpreter, memoryview argument` | 64.1 µs ±3% | 201.74× faster |
| default + JIT | `thread, bytes argument` | 31 µs ±3% | 416.72× faster |
| free-threaded | `process, bytes argument` | 26.8 ms ±5% | baseline |
| free-threaded | `process, SharedMemory` | 5.78 ms ±2% | 4.63× faster |
| free-threaded | `interpreter, bytes argument` | 1.3 ms ±2% | 20.55× faster |
| free-threaded | `interpreter, memoryview argument` | 76.5 µs ±1% | 350.17× faster |
| free-threaded | `thread, bytes argument` | 22.9 µs ±2% | 1168.09× faster |

Creating the shared memory, copying the data in and removing it are part of the time. The pools, and the segment that is used again, exist before the timing starts.

## Sources

- [`multiprocessing.shared_memory`](https://docs.python.org/3.15/library/multiprocessing.shared_memory.html)
- [`concurrent.interpreters`: sharing objects](https://docs.python.org/3.15/library/concurrent.interpreters.html#sharing-objects)

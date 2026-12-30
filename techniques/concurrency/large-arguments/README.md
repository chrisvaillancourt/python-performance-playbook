# Don't pickle large data to reach a worker

Sending 16 MiB of `bytes` to a process pickles it, pushes it through a pipe and copies it again. That took 12.7 ms. Through shared memory it was 2.19× faster. To an interpreter in the same process, a `memoryview` was 203× faster, because it isn't copied at all, and to a thread 394×.

```python
# Threads: just pass the object
pool.submit(parse, data)

# Interpreters: a memoryview shares the buffer
interpreter_pool.submit(parse, memoryview(data))

# Processes: put it in shared memory and pass the name
memory = SharedMemory(create=True, size=len(data))
memory.buf[: len(data)] = data
process_pool.submit(parse_shared, memory.name)
```

In the worker, open it with `SharedMemory(name, track=False)` (3.13), so that the worker's resource tracker doesn't try to delete it.

## Use it when

- Arguments or results are larger than about 100 KB, and they are bytes, arrays or anything else that supports the buffer protocol.

## Don't use it when

- The worker can read the data itself. Passing a file name or a query is cheaper than any of these.
- The data is made of Python objects. A dict can't go through shared memory. It has to be pickled, or shared between threads.
- The worker writes to a shared buffer that others read. That needs a lock.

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

Creating the shared memory, copying the data in and removing it are part of the time. The pools exist before the timing starts.

## Sources

- [`multiprocessing.shared_memory`](https://docs.python.org/3.15/library/multiprocessing.shared_memory.html)
- [`concurrent.interpreters`: sharing objects](https://docs.python.org/3.15/library/concurrent.interpreters.html#sharing-objects)

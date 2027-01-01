# Don't pickle large data to reach a worker

Sending `bytes` to a process pickles them and pushes them through a pipe. For 16 MiB that took 13.6 ms. Through a new segment of shared memory it took 6.64 ms, and 1.5 ms when the segment was there already. A `memoryview` reached an interpreter in the same process in 0.07 ms, because it isn't copied at all.

That is only the time to hand the data over. With a worker that read all 16 MiB for a checksum, a new segment made no clear difference on the default build. A `memoryview` made the whole step 5.20× faster.

So prefer an interpreter, or a thread on the free-threaded build. If it has to be a process, make one segment and use it again. That was faster than pickling at every size, 1.22× at 100 KB and 3.42× at 1 MiB. A new segment for 100 KB was 1.31× slower.

```python
thread_pool.submit(parse, data)  # just pass the object
interpreter_pool.submit(checksum, memoryview(data))  # shares the buffer

# Processes: pass the name of the segment and the size of the data
memory = SharedMemory(create=True, size=LARGEST)
try:
    for data in blocks:
        memory.buf[: len(data)] = data
        result = process_pool.submit(parse_shared, memory.name, len(data)).result()
finally:
    memory.close()
    memory.unlink()  # otherwise it stays in memory until the program ends
```

An interpreter gets a `memoryview`. `zlib`, `struct` and NumPy read it, but it has no `split` or `decode`, and `json.loads` refuses it. If the function needs `bytes`, pass the `bytes` themselves. They are copied once. Handing over 16 MiB that way took @@time of default: 16 MiB, the worker reads one byte / interpreter, bytes@@, and 1 MiB @@time of default: 1 MiB, the worker reads one byte / interpreter, bytes@@.

You need one segment for each task that runs at the same time. The worker opens it with `SharedMemory(name)` and reads `buf[:size]`. A process that `multiprocessing` didn't start also needs `track=False` (3.13), or the segment is deleted when it ends.

## Use it when

- Arguments or results support the buffer protocol, like bytes and arrays, and are larger than about 100 KB. A new segment for each task needs about 1 MiB to pay off.

## Don't use it when

- The worker can read the data itself.
- The data is made of Python objects. It has to be pickled, or shared between threads.
- Someone writes to a buffer while others read it. That needs a lock.
- `/dev/shm` is small, as in many containers. Writing past its limit kills the process with a bus error.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 57 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 100 KB, the worker reads one byte | `process, bytes` | 241 µs ±4%, baseline | 251 µs ±4%, baseline | 199 µs ±2%, baseline |
| 100 KB, the worker reads one byte | `process, new SharedMemory` | 310 µs ±4%, 1.29× slower | 325 µs ±4%, 1.30× slower | 290 µs ±4%, 1.46× slower |
| 100 KB, the worker reads one byte | `process, SharedMemory used again` | 197 µs ±1%, 1.22× faster | 205 µs ±2%, 1.23× faster | 160 µs ±1%, 1.24× faster |
| 100 KB, the worker reads one byte | `interpreter, memoryview` | 66.7 µs ±2%, 3.61× faster | 67.5 µs ±4%, 3.71× faster | 80.4 µs ±1%, 2.47× faster |
| 100 KB, the worker reads one byte | `interpreter, bytes` | 68.1 µs ±3%, 3.54× faster | 67.6 µs ±4%, 3.71× faster | 83.1 µs ±1%, 2.39× faster |
| 1 MiB, the worker reads one byte | `process, bytes` | 1.1 ms ±2%, baseline | 1.09 ms ±3%, baseline | 1.07 ms ±4%, baseline |
| 1 MiB, the worker reads one byte | `process, new SharedMemory` | 703 µs ±4%, 1.57× faster | 705 µs ±6%, 1.54× faster | 700 µs ±6%, 1.53× faster |
| 1 MiB, the worker reads one byte | `process, SharedMemory used again` | 320 µs ±5%, 3.44× faster | 316 µs ±6%, 3.44× faster | 241 µs ±9%, 4.45× faster |
| 1 MiB, the worker reads one byte | `interpreter, memoryview` | 66.6 µs ±2%, 16.54× faster | 66.4 µs ±5%, 16.39× faster | 82.1 µs ±2%, 13.07× faster |
| 1 MiB, the worker reads one byte | `interpreter, bytes` | 166 µs ±2%, 6.62× faster | 170 µs ±3%, 6.39× faster | 187 µs ±5%, 5.75× faster |
| 16 MiB, the worker reads one byte | `process, bytes` | 14.6 ms ±5%, baseline | 13.4 ms ±3%, baseline | 29.8 ms ±7%, baseline |
| 16 MiB, the worker reads one byte | `process, new SharedMemory` | 8.76 ms ±8%, 1.67× faster | 6.62 ms ±5%, 2.02× faster | 7.3 ms ±8%, 4.08× faster |
| 16 MiB, the worker reads one byte | `process, SharedMemory used again` | 1.5 ms ±3%, 9.77× faster | 1.44 ms ±2%, 9.27× faster | 1.44 ms ±2%, 20.74× faster |
| 16 MiB, the worker reads one byte | `interpreter, memoryview` | 68.4 µs ±3%, 214.05× faster | 65.5 µs ±3%, 204.29× faster | 81.3 µs ±2%, 366.40× faster |
| 16 MiB, the worker reads one byte | `interpreter, bytes` | 1.31 ms ±1%, 11.15× faster | 1.28 ms ±1%, 10.43× faster | 1.33 ms ±1%, 22.45× faster |
| 16 MiB, the worker reads it all | `process, bytes` | 20.2 ms ±5%, baseline | 16.4 ms ±4%, baseline | 36.6 ms ±6%, baseline |
| 16 MiB, the worker reads it all | `process, new SharedMemory` | 17.1 ms ±4%, 1.18× faster | 10.9 ms ±8%, 1.50× faster | 14.7 ms ±9%, 2.49× faster |
| 16 MiB, the worker reads it all | `interpreter, memoryview` | 3.31 ms ±2%, 6.12× faster | 3.26 ms ±2%, 5.04× faster | 3.22 ms ±2%, 11.36× faster |
| 16 MiB, the worker reads it all | `thread, bytes` | 3.26 ms ±2%, 6.22× faster | 3.24 ms ±2%, 5.06× faster | 3.16 ms ±2%, 11.59× faster |

Creating the shared memory, copying the data in and removing it are part of the time. The pools, and the segment that is used again, exist before the timing starts.

## Sources

- [`multiprocessing.shared_memory`](https://docs.python.org/3.15/library/multiprocessing.shared_memory.html)
- [`concurrent.interpreters`: sharing objects](https://docs.python.org/3.15/library/concurrent.interpreters.html#sharing-objects)

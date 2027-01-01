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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 5 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 100 KB, the worker reads one byte | `process, bytes` | 259 µs ±6%, baseline | 242 µs ±2%, baseline | 203 µs ±3%, baseline |
| 100 KB, the worker reads one byte | `process, new SharedMemory` | 339 µs ±8%, 1.31× slower | 318 µs ±4%, 1.31× slower | 303 µs ±7%, 1.49× slower |
| 100 KB, the worker reads one byte | `process, SharedMemory used again` | 213 µs ±6%, 1.22× faster | 205 µs ±2%, 1.18× faster | 163 µs ±2%, 1.25× faster |
| 100 KB, the worker reads one byte | `interpreter, memoryview` | 70.7 µs ±16%, 3.67× faster | 67.2 µs ±3%, 3.61× faster | 82.6 µs ±2%, 2.46× faster |
| 1 MiB, the worker reads one byte | `process, bytes` | 1.12 ms ±3%, baseline | 1.13 ms ±3%, baseline | 1.22 ms ±8%, baseline |
| 1 MiB, the worker reads one byte | `process, new SharedMemory` | 789 µs ±6%, 1.42× faster | 794 µs ±9%, 1.42× faster | 776 µs ±11%, 1.57× faster |
| 1 MiB, the worker reads one byte | `process, SharedMemory used again` | 329 µs ±8%, 3.42× faster | 304 µs ±5%, 3.72× faster | 300 µs ±13%, 4.05× faster |
| 1 MiB, the worker reads one byte | `interpreter, memoryview` | 66.9 µs ±1%, 16.79× faster | 65.3 µs ±3%, 17.32× faster | 85.8 µs ±6%, 14.16× faster |
| 16 MiB, the worker reads one byte | `process, bytes` | 13.6 ms ±4%, baseline | 13.4 ms ±4%, baseline | 31.4 ms ±9%, baseline |
| 16 MiB, the worker reads one byte | `process, new SharedMemory` | 6.64 ms ±5%, 2.04× faster | 6.66 ms ±8%, 2.01× faster | 8.83 ms ±8%, 3.56× faster |
| 16 MiB, the worker reads one byte | `process, SharedMemory used again` | 1.5 ms ±2%, 9.02× faster | 1.48 ms ±3%, 9.07× faster | 1.6 ms ±5%, 19.66× faster |
| 16 MiB, the worker reads one byte | `interpreter, memoryview` | 67.5 µs ±4%, 200.85× faster | 69 µs ±7%, 194.19× faster | 85.5 µs ±4%, 367.64× faster |
| 16 MiB, the worker reads it all | `process, bytes` | 17.7 ms ±7%, baseline | 18 ms ±7%, baseline | 39.9 ms ±7%, baseline |
| 16 MiB, the worker reads it all | `process, new SharedMemory` | 16.4 ms ±6%, within noise | 12.5 ms ±13%, 1.44× faster | 16.8 ms ±5%, 2.38× faster |
| 16 MiB, the worker reads it all | `interpreter, memoryview` | 3.4 ms ±4%, 5.20× faster | 3.34 ms ±2%, 5.39× faster | 3.8 ms ±21%, 10.50× faster |
| 16 MiB, the worker reads it all | `thread, bytes` | 3.36 ms ±5%, 5.26× faster | 3.21 ms ±2%, 5.61× faster | 3.29 ms ±1%, 12.13× faster |

Creating the shared memory, copying the data in and removing it are part of the time. The pools, and the segment that is used again, exist before the timing starts.

## Sources

- [`multiprocessing.shared_memory`](https://docs.python.org/3.15/library/multiprocessing.shared_memory.html)
- [`concurrent.interpreters`: sharing objects](https://docs.python.org/3.15/library/concurrent.interpreters.html#sharing-objects)

# Keep large buffers out of the pickle

By default pickle copies a buffer into its output and copies it again when it loads. With protocol 5 you can hand the buffers over separately. A round trip of a record with a 16 MiB buffer took 3.95 ms in-band and 1.24 µs out-of-band, because nothing is copied.

```python
buffers = []
data = pickle.dumps(
    {"name": "tile", "data": pickle.PickleBuffer(tile)},
    protocol=5,
    buffer_callback=buffers.append,
)
# send data, then each buffer, over your own channel
record = pickle.loads(data, buffers=buffers)
```

NumPy arrays support this without `PickleBuffer`: `pickle.dumps(array, protocol=5, buffer_callback=buffers.append)`.

## Use it when

- You write the transport: a socket, a file format, shared memory.
- The objects hold large arrays.

## Don't use it when

- You use `multiprocessing` or `concurrent.futures`. They pickle for you and don't take the buffers out. See [large arguments](../../concurrency/large-arguments/README.md).
- The buffer changes before the receiver reads it. The receiver sees the same memory, not a snapshot.
- The data comes from someone you don't trust. Unpickling can run any code.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `pickle.dumps(record)` | 3.95 ms ±3% | baseline |
| default | `pickle.dumps(record, buffer_callback=...)` | 1.24 µs ±2% | 3199.64× faster |
| default + JIT | `pickle.dumps(record)` | 4.09 ms ±4% | baseline |
| default + JIT | `pickle.dumps(record, buffer_callback=...)` | 1.21 µs ±2% | 3382.94× faster |
| free-threaded | `pickle.dumps(record)` | 3.46 ms ±1% | baseline |
| free-threaded | `pickle.dumps(record, buffer_callback=...)` | 1.25 µs ±2% | 2774.53× faster |

## Sources

- [Out-of-band buffers](https://docs.python.org/3.15/library/pickle.html#out-of-band-buffers)
- [PEP 574, Pickle protocol 5 with out-of-band data](https://peps.python.org/pep-0574/)

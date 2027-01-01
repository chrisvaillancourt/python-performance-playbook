# Pickle large buffers straight to the file

`pickle.dumps` copies a large buffer into its output, and `pickle.loads` copies it out again. Give pickle the file instead. `pickle.dump(record, file)` writes the buffer straight to it, and `pickle.load(file)` reads it straight into the new object. With 16 MiB that was 1.2 to 1.8× faster than `dumps`, `write`, `read` and `loads`. Through a socket with `makefile()` it was 3 to 4× faster on the default build, and 2 to 2.6× on the free-threaded one.

```python
with open(path, "wb") as file:
    pickle.dump(record, file)

writer = connection.makefile("wb")
pickle.dump(record, writer)
writer.flush()

reader = connection.makefile("rb")  # keep it for the next record, because it reads ahead
record = pickle.load(reader)
```

With protocol 5 you can also take the buffers out and send them separately. On the default build that was no faster than `dump` and `load`, through a file or through a socket. It is worth the trouble if the data should go to a place of your choice, such as shared memory or a buffer that you use again. pickle itself then copies nothing, and needed 1.6 µs instead of 4.3 ms.

```python
buffers = []
data = pickle.dumps(
    {"name": "tile", "data": pickle.PickleBuffer(tile)},
    protocol=5,
    buffer_callback=buffers.append,
)
# send the sizes, then data, then buffers[0].raw()
record = pickle.loads(data, buffers=[received])
```

Receive into a `bytearray`. Then `record["data"]` is that `bytearray`, or a read-only `memoryview` of it if the sender's `tile` was read-only, such as `bytes`. If you receive into `bytes`, NumPy arrays come back read-only. Within one program, pass `buffers[0].raw()` and not the `PickleBuffer`, which has no length and no index.

NumPy arrays need no `PickleBuffer`, only `buffer_callback=`. A slice with gaps, such as `array[:, ::2]`, is still copied into the pickle.

## Use it when

- You store or send objects that hold large arrays or buffers.

## Don't use it when

- You use `multiprocessing` or `concurrent.futures`. They pickle for you and don't take the buffers out. See [large arguments](../../concurrency/large-arguments/README.md).
- You take the buffers out, and the data may change before it is sent. They are the same memory, not a snapshot.
- The data comes from someone you don't trust. Unpickling can run any code.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| only pickle and unpickle | `dumps(), loads()` | 4.32 ms ±3%, baseline | 4.23 ms ±6%, baseline | 3.52 ms ±3%, baseline |
| only pickle and unpickle | `dumps(buffer_callback=), loads(buffers=)` | 1.61 µs ±4%, 2683.08× faster | 1.52 µs ±3%, 2777.34× faster | 1.55 µs ±2%, 2267.39× faster |
| through a file | `dumps(), write, read, loads()` | 9.2 ms ±11%, baseline | 9.08 ms ±12%, baseline | 9.15 ms ±4%, baseline |
| through a file | `dump(), load()` | 5.16 ms ±2%, 1.78× faster | 6.1 ms ±16%, 1.49× faster | 6.22 ms ±4%, 1.47× faster |
| through a file | `dumps(buffer_callback=), loads(buffers=)` | 5.17 ms ±2%, 1.78× faster | 5.22 ms ±3%, 1.74× faster | 5.29 ms ±5%, 1.73× faster |
| through a socket | `dumps(), send, receive, loads()` | 8.66 ms ±10%, baseline | 7.27 ms ±3%, baseline | 7.34 ms ±9%, baseline |
| through a socket | `dump(), load() on makefile()` | 2.92 ms ±2%, 2.96× faster | 2.98 ms ±2%, 2.44× faster | 3.61 ms ±2%, 2.04× faster |
| through a socket | `dumps(buffer_callback=), loads(buffers=)` | 2.84 ms ±3%, 3.05× faster | 2.87 ms ±5%, 2.53× faster | 2.85 ms ±2%, 2.57× faster |

## Sources

- [`_Pickler_write_bytes` in the CPython source](https://github.com/python/cpython/blob/3.15/Modules/_pickle.c), which writes large data past the buffer
- [Out-of-band buffers](https://docs.python.org/3.15/library/pickle.html#out-of-band-buffers)
- [PEP 574, Pickle protocol 5 with out-of-band data](https://peps.python.org/pep-0574/)

# Keep large buffers out of the pickle

`pickle.dumps` copies a large buffer into its output, and `pickle.loads` copies it out again. If you have a file, hand it to pickle: `pickle.dump(record, file)` writes the buffer straight to it, and `pickle.load(file)` reads it straight into the new object. With 16 MiB that was @@ratio: through a file, dump and load@@ faster than `dumps`, `write`, `read` and `loads`, and @@ratio: through a socket, dump and load on makefile@@ with the `makefile()` of a socket.

If you move the bytes yourself, take the buffers out with protocol 5 and send them separately. Through a socket that was @@ratio: through a socket, buffer_callback@@ faster. pickle itself then copies nothing (@@time: only pickle, buffer_callback@@ instead of @@time: only pickle, dumps and loads@@).

```python
pickle.dump(record, file)  # to a file

buffers = []  # or through a channel of your own
data = pickle.dumps(
    {"name": "tile", "data": pickle.PickleBuffer(tile)},
    protocol=5,
    buffer_callback=buffers.append,
)
# send the sizes, then data, then buffers[0].raw()
record = pickle.loads(data, buffers=[received])
```

`record["data"]` is then the object you passed in `buffers`. Receive into a `bytearray`. With `bytes`, NumPy arrays come back read-only, and a `PickleBuffer` has no length and no index.

NumPy arrays need no `PickleBuffer`, only `buffer_callback=`. A slice with gaps, such as `array[:, ::2]`, is still copied into the pickle.

## Use it when

- You store or send objects that hold large arrays or buffers.

## Don't use it when

- You use `multiprocessing` or `concurrent.futures`. They pickle for you and don't take the buffers out. See [large arguments](../../concurrency/large-arguments/README.md).
- The buffer may change before it is sent. It is the same memory, not a snapshot.
- The data comes from someone you don't trust. Unpickling can run any code.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 8 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| only pickle and unpickle | `dumps(), loads()` | 7.29 ms ±10%, baseline | 8.29 ms ±13%, baseline | 4.65 ms ±10%, baseline |
| only pickle and unpickle | `dumps(buffer_callback=), loads(buffers=)` | 1.69 µs ±10%, 4306.33× faster | 2.23 µs ±17%, 3719.05× faster | 1.92 µs ±19%, 2426.16× faster |
| through a file | `dumps(), write, read, loads()` | 12.2 ms ±4%, baseline | 14.3 ms ±14%, baseline | 18.2 ms ±6%, baseline |
| through a file | `dump(), load()` | 10.5 ms ±11%, 1.17× faster | 9.82 ms ±8%, 1.46× faster | 13.8 ms ±8%, 1.32× faster |
| through a file | `dumps(buffer_callback=), loads(buffers=)` | 10.6 ms ±18%, within noise | 9.89 ms ±11%, 1.45× faster | 12.2 ms ±9%, 1.49× faster |
| through a socket | `dumps(), send, receive, loads()` | 16.1 ms ±6%, baseline | 15.1 ms ±9%, baseline | 14.3 ms ±9%, baseline |
| through a socket | `dump(), load() on makefile()` | 3.95 ms ±8%, 4.08× faster | 3.53 ms ±9%, 4.27× faster | 5.5 ms ±9%, 2.61× faster |
| through a socket | `dumps(buffer_callback=), loads(buffers=)` | 4.68 ms ±7%, 3.45× faster | 4.17 ms ±10%, 3.62× faster | 5.21 ms ±6%, 2.75× faster |

## Sources

- [`_Pickler_write_bytes` in the CPython source](https://github.com/python/cpython/blob/3.15/Modules/_pickle.c), which writes large data past the buffer
- [Out-of-band buffers](https://docs.python.org/3.15/library/pickle.html#out-of-band-buffers)
- [PEP 574, Pickle protocol 5 with out-of-band data](https://peps.python.org/pep-0574/)

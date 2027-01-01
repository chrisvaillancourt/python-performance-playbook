# Slice a `memoryview` when a loop copies the rest of a buffer again and again

A slice of `bytes` is a copy. A slice of a `memoryview` only points into the original. This matters most when a loop shortens a buffer from the front: taking 64 KiB at a time from 6.25 MiB took @@time: bytes, shorten 6.25 MiB@@ with `bytes` and @@time: memoryview, shorten 6.25 MiB@@ with a view.

For cutting pieces, the gain depends on what follows. The cut alone was @@ratio: memoryview against bytes, cut 64 KiB pieces@@ for 64 KiB pieces. Together with writing them to a file it was @@ratio: memoryview against bytes, cut and write 64 KiB pieces@@, and with hashing them @@ratio: memoryview against bytes, cut and hash 64 KiB pieces@@. For 16-byte pieces the view was @@ratio: memoryview against bytes, cut 16 B pieces@@, because creating it costs more than copying a few bytes.

```python
sock.sendall(data)  # sends everything, and doesn't copy the rest

view = memoryview(data)  # when you need the loop yourself
while view:
    sent = sock.send(view[:65536])
    view = view[sent:]  # with bytes, this copies the rest every time
```

## Use it when

- You shorten a buffer from the front in a loop. With `bytes` the time grows with the square of the size.
- You send or write large pieces of a large buffer.

## Don't use it when

- The pieces are small, or you hash each one. Slice the `bytes`. For fields of a few bytes use [`struct`](../binary-records/README.md).
- You keep a small piece of a large buffer for long. The view keeps the whole buffer in memory. Copy the piece with `bytes(view[a:b])`.
- You need methods such as `find` or `split`. A view has none of them.
- The buffer is a `bytearray` that must grow or shrink. It can't be resized while a view exists.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 42 timings varies by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| cut 16 B pieces | `bytes` | 4.12 µs ±8%, baseline | 4.21 µs ±3%, baseline | 4.39 µs ±1%, baseline |
| cut 16 B pieces | `memoryview` | 5.32 µs ±2%, 1.29× slower | 5.6 µs ±1%, 1.33× slower | 5.65 µs ±1%, 1.29× slower |
| cut 4 KiB pieces | `bytes` | 12.2 µs ±2%, baseline | 12.8 µs ±4%, baseline | 10.1 µs ±11%, baseline |
| cut 4 KiB pieces | `memoryview` | 6.26 µs ±1%, 1.95× faster | 6.86 µs ±2%, 1.86× faster | 6.86 µs ±1%, 1.48× faster |
| cut 64 KiB pieces | `bytes` | 249 µs ±2%, baseline | 249 µs ±4%, baseline | 270 µs ±1%, baseline |
| cut 64 KiB pieces | `memoryview` | 6.36 µs ±1%, 39.16× faster | 6.79 µs ±1%, 36.63× faster | 6.96 µs ±1%, 38.87× faster |
| cut and hash 4 KiB pieces | `bytes` | 260 µs ±1%, baseline | 259 µs ±2%, baseline | 257 µs ±2%, baseline |
| cut and hash 4 KiB pieces | `memoryview` | 254 µs ±1%, within noise | 254 µs ±2%, within noise | 252 µs ±2%, within noise |
| cut and hash 64 KiB pieces | `bytes` | 3.79 ms ±2%, baseline | 3.83 ms ±1%, baseline | 3.84 ms ±1%, baseline |
| cut and hash 64 KiB pieces | `memoryview` | 3.58 ms ±1%, 1.06× faster | 3.64 ms ±1%, 1.05× faster | 3.63 ms ±1%, 1.06× faster |
| cut and write 64 KiB pieces | `bytes` | 471 µs ±1%, baseline | 473 µs ±1%, baseline | 484 µs ±1%, baseline |
| cut and write 64 KiB pieces | `memoryview` | 302 µs ±1%, 1.56× faster | 310 µs ±6%, 1.52× faster | 304 µs ±1%, 1.59× faster |
| shorten 6.25 MiB by 64 KiB at a time | `bytes` | 22.5 ms ±1%, baseline | 22.8 ms ±4%, baseline | 23.2 ms ±1%, baseline |
| shorten 6.25 MiB by 64 KiB at a time | `memoryview` | 4.39 µs ±1%, 5124.10× faster | 3.5 µs ±1%, 6497.33× faster | 4.45 µs ±2%, 5214.29× faster |

Each run cuts 100 pieces.

## Sources

- [`memoryview`](https://docs.python.org/3.15/builtins/stdtypes.html#memory-views)

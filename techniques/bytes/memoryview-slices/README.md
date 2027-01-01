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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 16 B pieces | `bytes` | 4.05 µs ±2%, baseline | 4.35 µs ±1%, baseline | 4.54 µs ±1%, baseline |
| 16 B pieces | `memoryview` | 5.34 µs ±2%, 1.32× slower | 5.73 µs ±1%, 1.32× slower | 5.73 µs ±2%, 1.26× slower |
| 4 KiB pieces | `bytes` | 10.3 µs ±1%, baseline | 11.1 µs ±0%, baseline | 9.97 µs ±1%, baseline |
| 4 KiB pieces | `memoryview` | 6.44 µs ±1%, 1.60× faster | 6.81 µs ±1%, 1.63× faster | 6.96 µs ±1%, 1.43× faster |
| 64 KiB pieces | `bytes` | 105 µs ±1%, baseline | 109 µs ±1%, baseline | 269 µs ±1%, baseline |
| 64 KiB pieces | `memoryview` | 6.43 µs ±1%, 16.41× faster | 6.81 µs ±1%, 15.96× faster | 6.97 µs ±3%, 38.56× faster |

Each run cuts 100 pieces.

## Sources

- [`memoryview`](https://docs.python.org/3.15/builtins/stdtypes.html#memory-views)

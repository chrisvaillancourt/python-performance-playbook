# Slice a `memoryview` when the pieces are large

A slice of `bytes` is a copy. A slice of a `memoryview` only points into the original. For 64 KiB pieces the view was 16.4× faster and for 4 KiB pieces 1.60×. For 16-byte pieces it was 1.32× slower, because creating a view object costs more than copying a few bytes.

```python
view = memoryview(data)
while view:
    sent = sock.send(view[:65536])
    view = view[sent:]  # with bytes, this copies the rest every time
```

## Use it when

- You send, hash, write or parse pieces of several kilobytes from a large buffer.
- You shorten a buffer from the front in a loop. With `bytes` the time grows with the square of the size.

## Don't use it when

- The pieces are small, such as fields of a few bytes. Slice the `bytes`, or use [`struct`](../binary-records/README.md).
- You keep a small piece of a large buffer for long. The view keeps the whole buffer in memory. Copy the piece with `bytes(view[a:b])`.
- You need methods such as `find`, `split` or `decode`. A view has none of them.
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

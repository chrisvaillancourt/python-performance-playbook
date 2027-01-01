# Take bytes out of a `bytearray` without copying

`bytearray.take_bytes()`, new in 3.15, returns a buffer's contents as `bytes` and leaves the buffer empty. It replaces `bytes(buffer)` followed by `buffer.clear()`, which copies everything first. For a 1 MiB buffer, filling it and handing it off was @@ratio: take_bytes against bytes(buffer), 1 MiB@@ on a cloud VM, and 1.70× faster on an Apple M3 Max, both on the default build. For 64 KiB it was @@ratio: take_bytes against bytes(buffer), 64 KiB@@, and for 4 KiB @@ratio: take_bytes against bytes(buffer), 4 KiB@@.

```python
# Before
data = bytes(buffer)
buffer.clear()

# After
data = buffer.take_bytes()

# Take only the first n bytes, such as one line of a protocol, and keep the rest
line = buffer.take_bytes(buffer.find(b"\n") + 1)
```

## Use it when

- You need a mutable buffer (parsing, `readinto`, editing in place) and the caller wants `bytes` at the end.
- The buffer is large enough for the copy to matter.

## Don't use it when

- You still need the buffer's contents afterward. `take_bytes()` removes what it returns.
- You only collect chunks and join them. For 1 MiB, a list and `b"".join(chunks)` was the fastest variant on every build, and it works on older versions of Python.
- The code must run on 3.14, which doesn't have the method. If you can fill an `io.BytesIO` instead, its `getvalue()` doesn't copy there either.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 4 KiB | `bytes(buffer); buffer.clear()` | 842 ns ±1%, baseline | 801 ns ±2%, baseline | 1.19 µs ±2%, baseline |
| 4 KiB | `buffer.take_bytes()` | 767 ns ±3%, 1.10× faster | 692 ns ±2%, 1.16× faster | 1.08 µs ±1%, 1.10× faster |
| 4 KiB | `BytesIO, then getvalue()` | 743 ns ±1%, 1.13× faster | 682 ns ±5%, 1.17× faster | 1.07 µs ±2%, 1.11× faster |
| 4 KiB | `b"".join(chunks)` | 491 ns ±1%, 1.72× faster | 409 ns ±2%, 1.96× faster | 549 ns ±2%, 2.16× faster |
| 64 KiB | `bytes(buffer); buffer.clear()` | 3.09 µs ±2%, baseline | 3.07 µs ±2%, baseline | 11.2 µs ±1%, baseline |
| 64 KiB | `buffer.take_bytes()` | 1.66 µs ±1%, 1.86× faster | 1.63 µs ±2%, 1.88× faster | 9.71 µs ±1%, 1.16× faster |
| 64 KiB | `BytesIO, then getvalue()` | 1.74 µs ±1%, 1.78× faster | 1.71 µs ±2%, 1.80× faster | 9.82 µs ±1%, 1.14× faster |
| 64 KiB | `b"".join(chunks)` | 1.57 µs ±1%, 1.97× faster | 1.45 µs ±2%, 2.13× faster | 1.81 µs ±1%, 6.22× faster |
| 1 MiB | `bytes(buffer); buffer.clear()` | 243 µs ±1%, baseline | 242 µs ±2%, baseline | 262 µs ±5%, baseline |
| 1 MiB | `buffer.take_bytes()` | 25.8 µs ±0%, 9.42× faster | 25.7 µs ±2%, 9.39× faster | 196 µs ±8%, 1.33× faster |
| 1 MiB | `BytesIO, then getvalue()` | 25.9 µs ±1%, 9.37× faster | 25.7 µs ±0%, 9.41× faster | 200 µs ±4%, 1.31× faster |
| 1 MiB | `b"".join(chunks)` | 23.7 µs ±0%, 10.21× faster | 23.7 µs ±0%, 10.18× faster | 23.7 µs ±3%, 11.02× faster |

An earlier run on a laptop, for 1 MiB only:

CPython 3.15.3 on Apple M3 Max, 16 cores, Darwin arm64. 2026-12-29, full run.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `bytes(buffer); buffer.clear()` | 31.8 µs ±5% | baseline |
| default | `buffer.take_bytes()` | 18.7 µs ±7% | 1.70× faster |
| default | `b"".join(chunks)` | 10.7 µs ±12% | 2.96× faster |
| default + JIT | `bytes(buffer); buffer.clear()` | 32 µs ±12% | baseline |
| default + JIT | `buffer.take_bytes()` | 18.1 µs ±13% | 1.77× faster |
| default + JIT | `b"".join(chunks)` | 9.97 µs ±2% | 3.21× faster |
| free-threaded | `bytes(buffer); buffer.clear()` | 105 µs ±2% | baseline |
| free-threaded | `buffer.take_bytes()` | 91.1 µs ±3% | 1.15× faster |
| free-threaded | `b"".join(chunks)` | 10.2 µs ±6% | 10.23× faster |

Every variant includes filling the buffer. On the free-threaded build, filling the `bytearray` takes most of the time, so avoiding the final copy saves little.

## Sources

- [What's New in Python 3.15: `bytearray.take_bytes()`](https://docs.python.org/3.15/whatsnew/3.15.html#other-language-changes)
- [gh-139871](https://github.com/python/cpython/issues/139871)
- [`BytesIO.getvalue` in 3.14](https://github.com/python/cpython/blob/3.14/Modules/_io/bytesio.c)

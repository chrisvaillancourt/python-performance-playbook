# Take bytes out of a `bytearray` without copying

`bytearray.take_bytes()`, new in 3.15, returns a buffer's contents as `bytes` and leaves the buffer empty. It replaces `bytes(buffer)` followed by `buffer.clear()`, which copies everything first. For a 1 MiB buffer built from 64 KiB chunks, the whole fill-and-hand-off ran 1.70× faster on an Apple M3 Max and 9.41× faster on a cloud VM, both on the default build.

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

- You only collect chunks and join them. A list and `b"".join(chunks)` was the fastest variant on every build, and works on older versions of Python.
- You still need the buffer's contents afterward. `take_bytes()` removes what it returns.
- The code must run on 3.14, which doesn't have the method.

## Results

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `bytes(buffer); buffer.clear()` | 239 µs ±2% | baseline |
| default | `buffer.take_bytes()` | 25.3 µs ±1% | 9.41× faster |
| default | `b"".join(chunks)` | 23.6 µs ±0% | 10.12× faster |
| default + JIT | `bytes(buffer); buffer.clear()` | 241 µs ±2% | baseline |
| default + JIT | `buffer.take_bytes()` | 25.4 µs ±1% | 9.47× faster |
| default + JIT | `b"".join(chunks)` | 23.4 µs ±0% | 10.31× faster |
| free-threaded | `bytes(buffer); buffer.clear()` | 258 µs ±5% | baseline |
| free-threaded | `buffer.take_bytes()` | 195 µs ±9% | 1.32× faster |
| free-threaded | `b"".join(chunks)` | 23.5 µs ±1% | 10.98× faster |

Every variant includes filling the buffer. On the free-threaded build, filling the `bytearray` takes most of the time, so avoiding the final copy saves little.

## Sources

- [What's New in Python 3.15: `bytearray.take_bytes()`](https://docs.python.org/3.15/whatsnew/3.15.html#other-language-changes)
- [gh-139871](https://github.com/python/cpython/issues/139871)

# Use `pybase64` for a lot of base64, and the standard library for the rest

Python 3.15 made its `base64` module faster, but a package is still far ahead for base 64 itself. For 64 KiB, `pybase64` encoded @@ratio: pybase64.b64encode against base64.b64encode, default@@ and decoded @@ratio: pybase64.b64decode against base64.b64decode, default@@ than the standard library of 3.15. It uses the vector instructions of the processor. For 32 bytes it was @@ratio: pybase64.b64encode against base64.b64encode, 32 bytes, default@@, but that is less than 0.1 µs.

If you need a `str`, as for JSON, ask for it with `b64encode_as_string`. That was @@ratio: pybase64.b64encode_as_string against base64.b64encode(data).decode(), default@@ than `base64.b64encode(data).decode()`. A separate `.decode()` copies the whole result and gives much of the gain away: `pybase64.b64encode(data).decode()` was only @@ratio: pybase64.b64encode(data).decode() against base64.b64encode(data).decode(), default@@.

Compared with 3.14, `b64encode` was @@ratio: base64.b64encode, default against 3.14@@ in 3.15, `b64decode` @@ratio: base64.b64decode, default against 3.14@@ and `bytes.hex` @@ratio: bytes.hex, default against 3.14@@. Base 32 was more than @@ratio, rounded: base 32, default against 3.14@@ faster and base 85 more than @@ratio, rounded: base 85, default against 3.14@@.

```python
text = pybase64.b64encode_as_string(data)  # a package
text = base64.b64encode(data).decode()
text = base64.b64encode(data, wrapcol=76).decode()  # new in 3.15: with line breaks
text = base64.b85encode(data).decode()  # 25% larger than the data; base64 is 33% larger
text = data.hex()
```

Base 32 and base 85 were pure Python code until 3.14. They are now written in C, so they are no longer a poor choice for anything larger than a key.

## Use it when

- `pybase64`: you encode or decode many megabytes, such as files in JSON or e-mail attachments.
- The standard library: the data is small, or you use another encoding. If you added a package for base 32 or base 85 because of its speed, test whether you still need it.
- You can choose the encoding. Base 85 makes the smallest text.

## Don't use it when

- The channel can carry bytes. Then don't encode at all.
- The code must also be fast on older versions of Python. This holds for the standard library. `pybase64` was as fast on 3.14.

## Results

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `base64.b64encode` | 66.6 µs ±20%, baseline | 25.3 µs ±25%, 2.63× faster | 25.4 µs ±21%, 2.62× faster |
| `base64.b64decode` | 60.3 µs ±14%, baseline | 31.1 µs ±3%, 1.94× faster | 31.3 µs ±2%, 1.92× faster |
| `pybase64.b64encode` | 2.26 µs ±9%, baseline | 2.02 µs ±7%, within noise | 2.36 µs ±4%, within noise |
| `pybase64.b64decode` | 2.38 µs ±14%, baseline | 2.23 µs ±2%, within noise | 2.4 µs ±5%, within noise |
| `base64.b64encode, 32 bytes` | 121 ns ±28%, baseline | 119 ns ±3%, within noise | 124 ns ±4%, within noise |
| `pybase64.b64encode, 32 bytes` | 38.8 ns ±24%, baseline | 37.5 ns ±3%, within noise | 43.8 ns ±9%, within noise |
| `base64.b32encode` | 3.71 ms ±20%, baseline | 29.4 µs ±24%, 126.10× faster | 32.3 µs ±31%, 114.72× faster |
| `base64.b32decode` | 5.67 ms ±27%, baseline | 38.6 µs ±22%, 146.87× faster | 38.2 µs ±8%, 148.55× faster |
| `base64.b85encode` | 3.8 ms ±33%, baseline | 64.9 µs ±2%, 58.54× faster | 64.8 µs ±1%, 58.68× faster |
| `base64.b85decode` | 4.92 ms ±27%, baseline | 98 µs ±3%, 50.17× faster | 97.7 µs ±3%, 50.34× faster |
| `bytes.hex` | 33.7 µs ±19%, baseline | 5.2 µs ±3%, 6.49× faster | 5.72 µs ±17%, 5.90× faster |
| `bytes.fromhex` | 57 µs ±21%, baseline | 53 µs ±10%, within noise | 52.3 µs ±4%, within noise |

The data has 64 KiB unless the name says otherwise. Each variant is compared with itself on 3.14.

## Sources

- [What's New in Python 3.15: optimizations](https://docs.python.org/3.15/whatsnew/3.15.html#optimizations)
- [`base64`](https://docs.python.org/3.15/library/base64.html)
- [pybase64](https://pypi.org/project/pybase64/), version 1.6.0, which has wheels for both builds

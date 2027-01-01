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

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 19 of 45 timings vary by more than 10%.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `base64.b64encode` | 62.5 µs ±8%, baseline | 23.3 µs ±1%, 2.68× faster | 25.5 µs ±23%, 2.45× faster |
| `base64.b64encode(data).decode()` | 72.9 µs ±28%, baseline | 29.4 µs ±19%, 2.48× faster | 30.1 µs ±21%, 2.42× faster |
| `base64.b64decode` | 62.9 µs ±20%, baseline | 31.4 µs ±3%, 2.00× faster | 38.8 µs ±33%, within noise |
| `pybase64.b64encode` | 2.27 µs ±1%, baseline | 2.23 µs ±2%, within noise | 2.36 µs ±2%, 1.04× slower |
| `pybase64.b64encode(data).decode()` | 6.89 µs ±1%, baseline | 6.85 µs ±1%, within noise | 7.14 µs ±1%, 1.04× slower |
| `pybase64.b64encode_as_string` | 2.26 µs ±1%, baseline | 2.22 µs ±1%, within noise | 2.48 µs ±7%, 1.10× slower |
| `pybase64.b64decode` | 2.25 µs ±2%, baseline | 2.35 µs ±14%, within noise | 2.42 µs ±6%, 1.08× slower |
| `base64.b64encode, 32 bytes` | 110 ns ±5%, baseline | 119 ns ±4%, within noise | 138 ns ±23%, within noise |
| `pybase64.b64encode, 32 bytes` | 36.5 ns ±11%, baseline | 36.9 ns ±1%, within noise | 47.3 ns ±21%, within noise |
| `base64.b32encode` | 3.6 ms ±14%, baseline | 35.8 µs ±33%, 100.83× faster | 28.6 µs ±5%, 125.97× faster |
| `base64.b32decode` | 5.59 ms ±25%, baseline | 36.7 µs ±1%, 152.32× faster | 39.4 µs ±20%, 141.82× faster |
| `base64.b85encode` | 3.87 ms ±26%, baseline | 65.4 µs ±1%, 59.21× faster | 66.4 µs ±6%, 58.35× faster |
| `base64.b85decode` | 4.33 ms ±18%, baseline | 97.5 µs ±1%, 44.42× faster | 98.9 µs ±1%, 43.80× faster |
| `bytes.hex` | 34.2 µs ±24%, baseline | 5.35 µs ±8%, 6.39× faster | 5.74 µs ±17%, 5.95× faster |
| `bytes.fromhex` | 52.5 µs ±3%, baseline | 52.9 µs ±4%, within noise | 58.2 µs ±26%, within noise |

The data has 64 KiB unless the name says otherwise. Each variant is compared with itself on 3.14.

## Sources

- [What's New in Python 3.15: optimizations](https://docs.python.org/3.15/whatsnew/3.15.html#optimizations)
- [`base64`](https://docs.python.org/3.15/library/base64.html)
- [pybase64](https://pypi.org/project/pybase64/), version 1.6.0, which has wheels for both builds

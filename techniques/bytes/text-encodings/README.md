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

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 23 of 45 timings vary by more than 10%.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `base64.b64encode` | 60.9 µs ±1%, baseline | 25.5 µs ±24%, 2.39× faster | 24.3 µs ±13%, 2.51× faster |
| `base64.b64encode(data).decode()` | 65.2 µs ±0%, baseline | 32.2 µs ±26%, 2.02× faster | 29.1 µs ±9%, 2.25× faster |
| `base64.b64decode` | 57.6 µs ±1%, baseline | 35 µs ±29%, 1.64× faster | 32.5 µs ±11%, 1.77× faster |
| `pybase64.b64encode` | 2.23 µs ±1%, baseline | 2.25 µs ±4%, within noise | 2.45 µs ±6%, 1.10× slower |
| `pybase64.b64encode(data).decode()` | 7.11 µs ±13%, baseline | 6.92 µs ±3%, within noise | 7.26 µs ±4%, within noise |
| `pybase64.b64encode_as_string` | 2.25 µs ±1%, baseline | 2.29 µs ±6%, within noise | 2.54 µs ±18%, within noise |
| `pybase64.b64decode` | 2.23 µs ±2%, baseline | 2.55 µs ±20%, within noise | 2.42 µs ±6%, 1.09× slower |
| `base64.b64encode, 32 bytes` | 114 ns ±20%, baseline | 126 ns ±15%, within noise | 143 ns ±20%, within noise |
| `pybase64.b64encode, 32 bytes` | 41.6 ns ±31%, baseline | 37.3 ns ±4%, within noise | 62.3 ns ±22%, within noise |
| `base64.b32encode` | 3.43 ms ±2%, baseline | 31 µs ±32%, 110.65× faster | 30.1 µs ±16%, 114.14× faster |
| `base64.b32decode` | 5 ms ±3%, baseline | 42 µs ±28%, 119.15× faster | 40.2 µs ±20%, 124.45× faster |
| `base64.b85encode` | 2.92 ms ±10%, baseline | 65.2 µs ±2%, 44.86× faster | 66.1 µs ±4%, 44.18× faster |
| `base64.b85decode` | 3.89 ms ±1%, baseline | 108 µs ±20%, 35.89× faster | 115 µs ±26%, 33.75× faster |
| `bytes.hex` | 31.5 µs ±2%, baseline | 5.71 µs ±26%, 5.51× faster | 5.44 µs ±3%, 5.78× faster |
| `bytes.fromhex` | 51.7 µs ±1%, baseline | 55.7 µs ±15%, within noise | 54 µs ±11%, within noise |

The data has 64 KiB unless the name says otherwise. Each variant is compared with itself on 3.14.

## Sources

- [What's New in Python 3.15: optimizations](https://docs.python.org/3.15/whatsnew/3.15.html#optimizations)
- [`base64`](https://docs.python.org/3.15/library/base64.html)
- [pybase64](https://pypi.org/project/pybase64/), version 1.6.0, which has wheels for both builds

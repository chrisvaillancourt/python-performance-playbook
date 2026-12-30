# Use `base64` again for large data

Older advice sends you to a third-party package for speed. In Python 3.15 the standard library caught up. Compared with 3.14 on the same machine, `b64encode` was 2.60× faster, `b64decode` 1.84×, `b32encode` 120×, `b32decode` 135×, `b85encode` 43.3×, `b85decode` 40.2× and `bytes.hex` 5.98×.

```python
text = base64.b64encode(data).decode()
text = base64.b64encode(data, wrapcol=76)  # new in 3.15: line breaks included
text = base64.b85encode(data).decode()  # 25% larger than the data; base64 is 33% larger
text = data.hex()
```

Base 32 and base 85 were pure Python code until 3.14. They are now written in C, so they are no longer a poor choice for anything larger than a key.

## Use it when

- You drop a dependency that you added only because the standard library was slow. Measure your own sizes first.
- You can choose the encoding. Base 85 makes the smallest text.

## Don't use it when

- The channel can carry bytes. Then don't encode at all.
- The code must also be fast on older versions of Python.

## Results

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `base64.b64encode` | 59.5 µs ±2%, baseline | 22.9 µs ±1%, 2.60× faster | 23.2 µs ±1%, 2.56× faster |
| `base64.b64decode` | 56.7 µs ±1%, baseline | 30.7 µs ±1%, 1.84× faster | 31 µs ±1%, 1.83× faster |
| `base64.b32encode` | 3.33 ms ±2%, baseline | 27.7 µs ±0%, 120.23× faster | 27.8 µs ±1%, 119.78× faster |
| `base64.b32decode` | 4.88 ms ±2%, baseline | 36.2 µs ±0%, 134.68× faster | 35.7 µs ±2%, 136.68× faster |
| `base64.b85encode` | 2.79 ms ±3%, baseline | 64.4 µs ±0%, 43.33× faster | 61.8 µs ±1%, 45.13× faster |
| `base64.b85decode` | 3.87 ms ±1%, baseline | 96.4 µs ±0%, 40.20× faster | 95.3 µs ±2%, 40.67× faster |
| `bytes.hex` | 30.8 µs ±1%, baseline | 5.15 µs ±0%, 5.98× faster | 5.22 µs ±2%, 5.90× faster |
| `bytes.fromhex` | 49.8 µs ±2%, baseline | 51.5 µs ±0%, 1.03× slower | 50.3 µs ±2%, within noise |

## Sources

- [What's New in Python 3.15: optimizations](https://docs.python.org/3.15/whatsnew/3.15.html#optimizations)
- [`base64`](https://docs.python.org/3.15/library/base64.html)

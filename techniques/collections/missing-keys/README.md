# Use `try` only when a missing key is rare

`try` costs nothing until it fails, and a raised exception is expensive. When every key was present, `try: data[key]` was the fastest form: `.get()` was 1.29× slower and `if key in data` 1.45× slower. With 10% of the keys missing, `try` and `.get()` were level, and with 50% missing `.get()` was 1.88× faster.

```python
value = data.get(key, 0)  # the default choice

try:  # a missing key is an error, or nearly never happens
    value = data[key]
except KeyError:
    value = compute(key)
```

## Use it when

- Choose `.get()` when missing keys are normal.
- Choose `try` when clearly fewer than one in ten is missing, or when the fallback is expensive and `.get(key, compute(key))` would compute it every time.

## Don't use it when

- You count or group. `Counter`, `defaultdict` and `setdefault` do that directly. See [grouping](../grouping/README.md).
- `None` is a valid value and you test the result of `.get()` for `None`. Pass `sentinel("MISSING")` (new in 3.15) as the default.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 0% missing | `try / except KeyError` | 18.6 µs ±1%, baseline | 13.6 µs ±1%, baseline | 22.1 µs ±1%, baseline |
| 0% missing | `data.get(key, 0)` | 24 µs ±1%, 1.29× slower | 17.7 µs ±2%, 1.31× slower | 27 µs ±1%, 1.22× slower |
| 0% missing | `if key in data` | 26.9 µs ±1%, 1.45× slower | 19.8 µs ±2%, 1.46× slower | 31.8 µs ±1%, 1.44× slower |
| 10% missing | `try / except KeyError` | 24.5 µs ±1%, baseline | 20.2 µs ±1%, baseline | 30.9 µs ±1%, baseline |
| 10% missing | `data.get(key, 0)` | 25 µs ±1%, within noise | 18.6 µs ±1%, 1.09× faster | 27.6 µs ±0%, 1.12× faster |
| 10% missing | `if key in data` | 26.7 µs ±0%, 1.09× slower | 20 µs ±1%, within noise | 31.1 µs ±1%, within noise |
| 50% missing | `try / except KeyError` | 45.4 µs ±11%, baseline | 42.7 µs ±2%, baseline | 60.5 µs ±1%, baseline |
| 50% missing | `data.get(key, 0)` | 24.2 µs ±1%, 1.88× faster | 18 µs ±2%, 2.38× faster | 26.7 µs ±1%, 2.26× faster |
| 50% missing | `if key in data` | 20 µs ±1%, 2.27× faster | 15.7 µs ±1%, 2.73× faster | 23.3 µs ±0%, 2.59× faster |

Each run looks up 1,000 keys.

## Sources

- [What's New in Python 3.11: "zero-cost" exceptions](https://docs.python.org/3.15/whatsnew/3.11.html#misc)
- [`dict.get`](https://docs.python.org/3.15/builtins/stdtypes.html#dict.get)

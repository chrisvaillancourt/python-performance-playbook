# Use `try` only when a missing key is rare

`try` costs nothing until it fails, and a raised exception is expensive. When every key was present, `try: data[key]` was the fastest form: `.get()` was 1.29× slower and `if key in data` 1.45× slower. With 10% of the keys missing, `try` and `.get()` were level, and with 50% missing `.get()` was 1.90× faster.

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 27 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 0% missing | `try / except KeyError` | 19.6 µs ±0%, baseline | 14.3 µs ±2%, baseline | 23.2 µs ±1%, baseline |
| 0% missing | `data.get(key, 0)` | 25.3 µs ±0%, 1.29× slower | 18.4 µs ±1%, 1.28× slower | 28.3 µs ±2%, 1.22× slower |
| 0% missing | `if key in data` | 28.4 µs ±0%, 1.45× slower | 20.7 µs ±0%, 1.44× slower | 33.3 µs ±1%, 1.44× slower |
| 10% missing | `try / except KeyError` | 25.8 µs ±0%, baseline | 21.3 µs ±2%, baseline | 32.6 µs ±1%, baseline |
| 10% missing | `data.get(key, 0)` | 26.3 µs ±0%, 1.02× slower | 19.7 µs ±4%, 1.08× faster | 29.2 µs ±1%, 1.11× faster |
| 10% missing | `if key in data` | 28.8 µs ±12%, within noise | 21.1 µs ±2%, within noise | 32.9 µs ±0%, within noise |
| 50% missing | `try / except KeyError` | 48.3 µs ±18%, baseline | 44.9 µs ±1%, baseline | 64 µs ±1%, baseline |
| 50% missing | `data.get(key, 0)` | 25.4 µs ±0%, 1.90× faster | 18.7 µs ±3%, 2.41× faster | 28.3 µs ±1%, 2.26× faster |
| 50% missing | `if key in data` | 21 µs ±0%, 2.30× faster | 16.6 µs ±2%, 2.71× faster | 24.7 µs ±1%, 2.60× faster |

Each run looks up 1,000 keys.

## Sources

- [What's New in Python 3.11: "zero-cost" exceptions](https://docs.python.org/3.15/whatsnew/3.11.html#misc)
- [`dict.get`](https://docs.python.org/3.15/builtins/stdtypes.html#dict.get)

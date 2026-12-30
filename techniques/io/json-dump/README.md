# Write JSON with `file.write(json.dumps(data))`

`json.dump(data, file)` took 6.13 ms for 2,000 records. `file.write(json.dumps(data))` produced the same text 5.78× faster. `dump` goes through the pure Python encoder and writes the text in small pieces, 48,001 of them here, while `dumps` runs in C.

```python
file.write(json.dumps(data))

encode = json.JSONEncoder(separators=(",", ":")).encode  # once
for record in records:
    file.write(encode(record) + "\n")
```

The second part matters when you pass options. `json.dumps(record, separators=...)` builds a new encoder on every call. Keeping one encoder was 1.47× faster.

## Use it when

- Always, as long as the text fits in memory.

## Don't use it when

- The document is so large that its text doesn't fit in memory. Write one record per line instead, if you can choose the format.
- JSON takes a large share of the time. Then a third-party encoder such as `orjson` or `msgspec` is the next step. Neither is measured here.

The [3.15 changelog](https://docs.python.org/3.15/whatsnew/changelog.html) says that `json` encodes strings up to 2.2 times faster if nothing in them needs escaping. That number isn't from here. `json.loads` has an `array_hook` argument since 3.15, which can turn arrays into tuples while parsing.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| one big document | `json.dump(records, file)` | 6.13 ms ±2%, baseline | 6.31 ms ±1%, baseline | 6.8 ms ±1%, baseline |
| one big document | `file.write(json.dumps(records))` | 1.06 ms ±1%, 5.78× faster | 1.06 ms ±0%, 5.97× faster | 1.26 ms ±1%, 5.42× faster |
| one line for each record | `json.dumps(record, separators=...)` | 3.48 ms ±2%, baseline | 3.2 ms ±2%, baseline | 4 ms ±4%, baseline |
| one line for each record | `one JSONEncoder(separators=...)` | 2.36 ms ±1%, 1.47× faster | 2.19 ms ±1%, 1.46× faster | 2.64 ms ±1%, 1.51× faster |

## Sources

- [`json`](https://docs.python.org/3.15/library/json.html)
- [`json.encoder` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/json/encoder.py), where `c_make_encoder` is used only for `dumps`

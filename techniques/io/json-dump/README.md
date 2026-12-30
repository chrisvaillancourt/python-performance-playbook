# Write JSON with `file.write(json.dumps(data))`

`json.dump(data, file)` took 6.61 ms for 2,000 records. `file.write(json.dumps(data))` produced the same text 5.46× faster. `dump` goes through the pure Python encoder and writes the text in small pieces, 48,001 of them here, while `dumps` runs in C.

```python
file.write(json.dumps(data))

encode = json.JSONEncoder(separators=(",", ":")).encode  # once
for record in records:
    file.write(encode(record) + "\n")

decode = json.JSONDecoder(parse_float=Decimal).decode  # once
records = [decode(line) for line in file]
```

The second part matters when you pass options. `json.dumps(record, separators=...)` builds a new encoder on every call. Keeping one encoder was 1.58× faster. The same holds for reading: `json.loads(line, parse_float=...)` builds a new decoder for every line, and keeping one was 1.90× faster. A decoder accepts only `str`, while `json.loads` also takes `bytes`.

## Use it when

- Always, as long as the text fits in memory.

## Don't use it when

- The document is so large that its text doesn't fit in memory. Write one record per line instead, if you can choose the format.
- JSON takes a large share of the time. Then [orjson or msgspec](../json-encoders/README.md) is the next step.

The [3.15 changelog](https://docs.python.org/3.15/whatsnew/changelog.html) says that `json` encodes strings up to 2.2 times faster if nothing in them needs escaping. That number isn't from here. `json.loads` has an `array_hook` argument since 3.15, which can turn arrays into tuples while parsing.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| one big document | `json.dump(records, file)` | 6.61 ms ±5%, baseline | 6.71 ms ±7%, baseline | 7.89 ms ±20%, baseline |
| one big document | `file.write(json.dumps(records))` | 1.21 ms ±14%, 5.46× faster | 1.14 ms ±4%, 5.90× faster | 1.43 ms ±18%, 5.52× faster |
| one line for each record | `json.dumps(record, separators=...)` | 4.01 ms ±18%, baseline | 3.38 ms ±3%, baseline | 4.54 ms ±15%, baseline |
| one line for each record | `one JSONEncoder(separators=...)` | 2.53 ms ±3%, 1.58× faster | 2.36 ms ±2%, 1.44× faster | 2.92 ms ±15%, 1.56× faster |
| read one line at a time | `json.loads(line, parse_float=Decimal)` | 4.35 ms ±12%, baseline | 4.17 ms ±7%, baseline | 4.66 ms ±2%, baseline |
| read one line at a time | `one JSONDecoder(parse_float=Decimal)` | 2.29 ms ±11%, 1.90× faster | 2.55 ms ±21%, 1.64× faster | 2.27 ms ±18%, 2.05× faster |

The file is an `io.StringIO`, so the time to write to a disk comes on top. Two other runs gave 5.78× and 6.33× for the first case, and one of them 2.02× for reading.

## Sources

- [`json`](https://docs.python.org/3.15/library/json.html)
- [`json.encoder` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/json/encoder.py), where `c_make_encoder` is used only for `dumps`

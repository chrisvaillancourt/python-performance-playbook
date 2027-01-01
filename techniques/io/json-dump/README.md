# Write JSON with `file.write(json.dumps(data))`

`json.dump(data, file)` took 7.35 ms for 2,000 records. `file.write(json.dumps(data))` produced the same text 5.62× faster. `dump` goes through the pure Python encoder and writes the text in small pieces, 48,001 of them here, while `dumps` runs in C.

```python
file.write(json.dumps(data))

encode = json.JSONEncoder(separators=(",", ":")).encode  # once
for record in records:
    file.write(encode(record) + "\n")

decode = json.JSONDecoder(parse_float=Decimal).decode  # once
records = [decode(line) for line in file]
```

The second part matters when you pass options. `json.dumps(record, separators=...)` builds a new encoder on every call. Keeping one encoder was 1.51× faster. The same holds for reading: `json.loads(line, parse_float=...)` builds a new decoder for every line, and keeping one was 1.99× faster. A decoder accepts only `str`, while `json.loads` also takes `bytes`.

## Use it when

- Always, as long as the text fits in memory.

## Don't use it when

- The document is so large that its text doesn't fit in memory. Write one record per line instead, if you can choose the format.
- JSON takes a large share of the time. Then [orjson or msgspec](../json-encoders/README.md) is the next step.

The [3.15 changelog](https://docs.python.org/3.15/whatsnew/changelog.html) says that `json` encodes strings up to 2.2 times faster if nothing in them needs escaping. That number isn't from here. `json.loads` has an `array_hook` argument since 3.15, which can turn arrays into tuples while parsing.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.10GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings. 5 of 18 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| one big document | `json.dump(records, file)` | 7.35 ms ±8%, baseline | 7.94 ms ±2%, baseline | 8.55 ms ±13%, baseline |
| one big document | `file.write(json.dumps(records))` | 1.31 ms ±8%, 5.62× faster | 1.25 ms ±9%, 6.35× faster | 1.53 ms ±9%, 5.59× faster |
| one line for each record | `json.dumps(record, separators=...)` | 4.37 ms ±8%, baseline | 3.93 ms ±6%, baseline | 4.82 ms ±7%, baseline |
| one line for each record | `one JSONEncoder(separators=...)` | 2.89 ms ±11%, 1.51× faster | 2.78 ms ±20%, 1.42× faster | 3.2 ms ±9%, 1.50× faster |
| read one line at a time | `json.loads(line, parse_float=Decimal)` | 5.1 ms ±8%, baseline | 4.72 ms ±9%, baseline | 5.48 ms ±6%, baseline |
| read one line at a time | `one JSONDecoder(parse_float=Decimal)` | 2.56 ms ±11%, 1.99× faster | 2.43 ms ±10%, 1.94× faster | 2.48 ms ±7%, 2.21× faster |

The file is an `io.StringIO`, so the time to write to a disk comes on top. Two other runs gave 5.78× and 6.33× for the first case, and one of them 2.02× for reading.

## Sources

- [`json`](https://docs.python.org/3.15/library/json.html)
- [`json.encoder` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/json/encoder.py), where `c_make_encoder` is used only for `dumps`

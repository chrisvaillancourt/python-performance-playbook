# Replace `json` with orjson or msgspec when JSON is the bottleneck

Writing is where the packages win: orjson wrote 2,000 records 6.13× faster than `json.dumps`, and msgspec 4.07×. Reading them into dicts was only about twice as fast, 2.15× and 2.24×. For single small records the gains were larger, up to 9.73× for writing and 4.62× for reading, because each call of `json` costs about a microsecond before it does anything.

The fastest way to read is with types. msgspec turned the JSON into `Struct` objects and checked every field in less time than it needed for plain dicts, 2.58× faster than `json.loads`, which checks nothing.

```python
data = orjson.dumps(record)  # bytes, not str
record = orjson.loads(data)


class User(msgspec.Struct):
    id: int
    name: str


decoder = msgspec.json.Decoder(list[User])  # once
users = decoder.decode(data)  # checks the types and creates the objects in one step
```

- **orjson** if you write a lot of JSON from dicts and dataclasses. It also writes NumPy arrays, with `option=orjson.OPT_SERIALIZE_NUMPY`.
- **msgspec** if you read JSON of a known shape, or use the free-threaded build.
- **`json`** if you need its exact output, or want no dependency.

## They are not drop-in replacements

| | `json` | orjson | msgspec |
|---|---|---|---|
| `dumps` returns | `str`, with spaces and `\u00e9` | compact `bytes` in UTF-8 | compact `bytes` in UTF-8 |
| `NaN` and infinity, writing | writes `NaN`, which isn't JSON | writes `null` | writes `null` |
| `NaN` and infinity, reading | works | error | error |
| Integer keys, `{1: 2}` | writes `"1"` | `TypeError`, unless `OPT_NON_STR_KEYS` is set | writes `"1"` |
| Integers over 64 bits, writing | works | `TypeError` | works |
| Integers over 64 bits, reading | exact | **a `float`, without an error** | exact |
| `datetime`, `UUID`, dataclass, `Enum` | `TypeError` | works | works |
| `Decimal`, `set`, `bytes` | `TypeError` | `TypeError` | works: text, array, base64 |
| Bad input raises | `json.JSONDecodeError` | `orjson.JSONDecodeError`, a subclass of it | `msgspec.DecodeError`, a `ValueError` |

The silent `float` is the one to watch for. Identifiers and amounts in base units, as in cryptocurrencies, can have more than 64 bits, and orjson rounds them.

A typed `msgspec.Struct` raises `ValidationError` when a field is missing or has the wrong type, with the path to it: ``Expected `int`, got `str` - at `$.id` ``. It ignores fields it doesn't know.

## Use it when

- A profile shows a good part of the time in `json`. Fix [`json.dump` and repeated options](../json-dump/README.md) first.
- You check the structure of the data after parsing. A typed `msgspec.Struct` does both at once.

## Don't use it when

- JSON takes a few percent of the time.
- You want orjson on the free-threaded build or in an [`InterpreterPoolExecutor`](../../concurrency/worker-pools/README.md). It has no free-threaded wheel, and its README rules out subinterpreters. msgspec has a wheel for the free-threaded build.
- Your files were written by `json.dumps` and may contain `NaN`. Neither package reads them.
- Other code reads the output and depends on details in the table above, such as the escaping or the exact type of an error.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| parse 2,000 records | `json.loads` | 1.64 ms ±19%, baseline | 1.44 ms ±1%, baseline |
| parse 2,000 records | `orjson.loads` | 760 µs ±4%, 2.15× faster | not available |
| parse 2,000 records | `msgspec Decoder` | 730 µs ±10%, 2.24× faster | 911 µs ±13%, 1.58× faster |
| parse 2,000 records | `msgspec Decoder(Struct), checks types` | 633 µs ±2%, 2.58× faster | 452 µs ±1%, 3.20× faster |
| parse one record | `json.loads` | 1.59 µs ±12%, baseline | 1.57 µs ±2%, baseline |
| parse one record | `orjson.loads` | 432 ns ±17%, 3.68× faster | not available |
| parse one record | `msgspec Decoder` | 345 ns ±15%, 4.62× faster | 471 ns ±1%, 3.34× faster |
| parse one record | `msgspec Decoder(Struct), checks types` | 328 ns ±16%, 4.84× faster | 340 ns ±2%, 4.64× faster |
| write 2,000 records | `json.dumps, then encode` | 1.12 ms ±2%, baseline | 1.26 ms ±1%, baseline |
| write 2,000 records | `one JSONEncoder, then encode` | 1.16 ms ±1%, 1.04× slower | 1.33 ms ±5%, within noise |
| write 2,000 records | `orjson.dumps` | 183 µs ±2%, 6.13× faster | not available |
| write 2,000 records | `msgspec Encoder` | 276 µs ±1%, 4.07× faster | 355 µs ±6%, 3.55× faster |
| write 2,000 records | `msgspec Encoder, from Struct` | 241 µs ±1%, 4.67× faster | 275 µs ±1%, 4.59× faster |
| write one record | `json.dumps, then encode` | 1.47 µs ±3%, baseline | 1.59 µs ±5%, baseline |
| write one record | `one JSONEncoder, then encode` | 1.31 µs ±2%, 1.12× faster | 1.39 µs ±1%, 1.15× faster |
| write one record | `orjson.dumps` | 151 ns ±2%, 9.73× faster | not available |
| write one record | `msgspec Encoder` | 219 ns ±13%, 6.69× faster | 249 ns ±1%, 6.39× faster |
| write one record | `msgspec Encoder, from Struct` | 191 ns ±1%, 7.68× faster | 212 ns ±6%, 7.53× faster |

json from Python 3.15.3, orjson 3.13.0 and msgspec 0.23.0. A record has six fields, one of them a short list, and takes about 110 bytes. All variants that write return `bytes`. A second run gave ratios within 12% of these. A third one, on a busy machine, gave the same order, with 1.90× and 1.86× for reading many records and 6.94× and 5.21× for writing them.

[Tests](../../../tests/test_claims.py) check the differences in the table above.

## Sources

- [`json`](https://docs.python.org/3.15/library/json.html)
- [orjson](https://github.com/ijl/orjson), whose README describes how it treats each type
- [msgspec](https://github.com/msgspec/msgspec)

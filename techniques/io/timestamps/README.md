# Parse ISO 8601 with `fromisoformat`

`datetime.fromisoformat(text)` was 44.5× faster than `strptime` with the same format, which interprets the format in Python on every call. Writing with `isoformat()` was 4.00× faster than `strftime`.

```python
moment = datetime.fromisoformat("2026-12-30T12:00:00Z")
text = moment.isoformat(timespec="seconds")
```

Older advice says `fromisoformat` reads only what `isoformat` writes. Since Python 3.11 it accepts most of ISO 8601, including `Z`, `20261230T120000` and fractions of a second.

## Use it when

- You parse timestamps from logs, JSON or databases. Most of those are ISO 8601.

## Don't use it when

- The format is something else, such as `30/Dec/2026`. `strptime` is for that. If the same few dates come up again and again, put a [cache](../../functions/cache/README.md) around it.
- You must reject every variation but one. `fromisoformat` accepts many spellings.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| parse | `datetime.strptime(text, format)` | 2.76 ms ±2%, baseline | 2.5 ms ±1%, baseline | 2.83 ms ±9%, baseline |
| parse | `datetime.fromisoformat(text)` | 62 µs ±2%, 44.54× faster | 61.5 µs ±2%, 40.71× faster | 67.8 µs ±1%, 41.77× faster |
| write | `moment.strftime(format)` | 1.03 ms ±2%, baseline | 1.06 ms ±2%, baseline | 1.1 ms ±2%, baseline |
| write | `moment.isoformat()` | 259 µs ±1%, 4.00× faster | 262 µs ±2%, 4.06× faster | 282 µs ±1%, 3.91× faster |

## Sources

- [`datetime.fromisoformat`](https://docs.python.org/3.15/library/datetime.html#datetime.datetime.fromisoformat)

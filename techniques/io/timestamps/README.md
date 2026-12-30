# Parse ISO 8601 with `fromisoformat`, and format each time once

`datetime.fromisoformat(text)` was about 40× faster than `strptime` with the same format, which interprets the format in Python on every call. Writing with `isoformat()` was 3.91× faster than `strftime`.

To count records by hour, don't format the time of each one. Counting by date and hour and formatting each group once was 10.66× faster than `strftime` for every record. If the times are still ISO 8601 text in one time zone, counting the first 13 characters was 16.76× faster, and saves the parsing as well.

```python
moment = datetime.fromisoformat("2026-12-30T12:00:00Z")
text = moment.isoformat(timespec="seconds")

hours = Counter([(moment.date(), moment.hour) for moment in moments])
hours = Counter([text[:13] for text in texts])  # "2026-12-30T12", if all are in one time zone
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
| parse | `datetime.strptime(text, format)` | 2.87 ms ±12%, baseline | 2.69 ms ±7%, baseline | 2.93 ms ±2%, baseline |
| parse | `datetime.fromisoformat(text)` | 72.8 µs ±26%, 39.43× faster | 63.9 µs ±1%, 42.13× faster | 72.6 µs ±13%, 40.41× faster |
| write | `moment.strftime(format)` | 1.1 ms ±7%, baseline | 1.13 ms ±7%, baseline | 1.23 ms ±20%, baseline |
| write | `moment.isoformat()` | 281 µs ±12%, 3.91× faster | 290 µs ±18%, 3.88× faster | 294 µs ±7%, 4.18× faster |
| count by hour | `strftime for each, then count` | 1.19 ms ±19%, baseline | 1.42 ms ±25%, baseline | 1.15 ms ±8%, baseline |
| count by hour | `count (date, hour), then format` | 112 µs ±8%, 10.66× faster | 103 µs ±1%, 13.78× faster | 119 µs ±2%, 9.69× faster |
| count by hour | `count isoformat(" ", "hours")` | 257 µs ±16%, 4.63× faster | 243 µs ±3%, 5.84× faster | 301 µs ±22%, 3.83× faster |
| count by hour | `count text[:13], without parsing` | 70.9 µs ±20%, 16.76× faster | 60 µs ±2%, 23.69× faster | 84.2 µs ±15%, 13.72× faster |

The 1,000 records of "count by hour" are spread over 24 hours. Two other runs gave 44.54× and 43.93× for `fromisoformat`, and one of them 10.90× for counting first.

## Sources

- [`datetime.fromisoformat`](https://docs.python.org/3.15/library/datetime.html#datetime.datetime.fromisoformat)

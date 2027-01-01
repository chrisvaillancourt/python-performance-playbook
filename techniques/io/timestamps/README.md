# Parse dates with `fromisoformat`, and format each time once

`datetime.fromisoformat(text)` was about @@ratio: parse 2026-12-30T12:00:00, fromisoformat@@ faster than `strptime`, which matches a regular expression and goes through its groups in Python on every call. If the format is another one but every text has the same width, put the parts in the right order first. For `30/Dec/2026:12:00:00`, as in web server logs, that was still @@ratio: parse 30/Dec/2026:12:00:00, rearrange@@ faster.

```python
moment = datetime.fromisoformat("2026-12-30T12:00:00Z")
text = moment.isoformat(timespec="seconds")

MONTHS = {"Jan": "01", "Feb": "02"}  # and so on
text = "30/Dec/2026:12:00:00"
moment = datetime.fromisoformat(f"{text[7:11]}-{MONTHS[text[3:6]]}-{text[:2]}T{text[12:]}")

hours = Counter([(moment.date(), moment.hour) for moment in moments])
hours = Counter([text[:13] for text in texts])  # "2026-12-30T12", if all are in one time zone
```

Writing with `isoformat(timespec="seconds")` was @@ratio: write, isoformat@@ faster than `strftime`. Without `timespec` it adds the microseconds, but only when they aren't zero. UTC is written as `+00:00`, not as `Z`.

To count records by hour, don't format the time of each one. Counting by date and hour and formatting each group once was @@ratio: count by hour, count (date, hour)@@ faster than `strftime` for every record. If the times are still ISO 8601 text in one time zone, counting the first 13 characters was @@ratio: count by hour, count text[:13]@@ faster, and saves the parsing as well.

Older advice says `fromisoformat` reads only what `isoformat` writes. Since Python 3.11 it accepts most of ISO 8601, including `Z`, `20261230T120000` and fractions of a second.

## Use it when

- You parse timestamps from logs, JSON or databases. Most of those are ISO 8601.

## Don't use it when

- The width of the parts varies, as in `3/Dec/2026`, or the names of months are in the user's language. `strptime` is for that. If the same few dates come up again and again, put a [cache](../../functions/cache/README.md) around it.
- You must reject every variation but one. `fromisoformat` accepts many spellings, and slices don't look at the characters between the parts.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 14 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| parse 2026-12-30T12:00:00 | `datetime.strptime(text, format)` | 2.8 ms ±1%, baseline | 2.71 ms ±8%, baseline | 2.92 ms ±1%, baseline |
| parse 2026-12-30T12:00:00 | `datetime.fromisoformat(text)` | 73.8 µs ±26%, 37.99× faster | 64.4 µs ±5%, 42.05× faster | 70.7 µs ±3%, 41.31× faster |
| parse 30/Dec/2026:12:00:00 | `datetime.strptime(text, format)` | 3.21 ms ±6%, baseline | 3.06 ms ±11%, baseline | 3.22 ms ±2%, baseline |
| parse 30/Dec/2026:12:00:00 | `rearrange for datetime.fromisoformat` | 240 µs ±3%, 13.40× faster | 229 µs ±13%, 13.39× faster | 262 µs ±4%, 12.28× faster |
| parse 30/Dec/2026:12:00:00 | `slices and int() for datetime()` | 344 µs ±12%, 9.35× faster | 337 µs ±20%, 9.10× faster | 389 µs ±3%, 8.27× faster |
| write | `moment.strftime(format)` | 1.1 ms ±10%, baseline | 1.09 ms ±4%, baseline | 1.45 ms ±46%, baseline |
| write | `moment.isoformat(timespec="seconds")` | 325 µs ±16%, 3.40× faster | 301 µs ±1%, 3.63× faster | 393 µs ±44%, 3.70× faster |
| count by hour | `strftime for each, then count` | 1.08 ms ±6%, baseline | 1.08 ms ±4%, baseline | 1.39 ms ±22%, baseline |
| count by hour | `count (date, hour), then format` | 113 µs ±16%, 9.58× faster | 106 µs ±13%, 10.18× faster | 125 µs ±11%, 11.15× faster |
| count by hour | `count text[:13], without parsing` | 66.8 µs ±11%, 16.21× faster | 60.6 µs ±6%, 17.74× faster | 85.9 µs ±18%, 16.17× faster |

The 1,000 records of "count by hour" are spread over 24 hours. Three earlier runs gave 39.43× to 44.54× for `fromisoformat`.

## Sources

- [`datetime.fromisoformat`](https://docs.python.org/3.15/library/datetime.html#datetime.datetime.fromisoformat)

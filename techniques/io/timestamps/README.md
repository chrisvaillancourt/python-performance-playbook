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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 24 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| parse 2026-12-30T12:00:00 | `datetime.strptime(text, format)` | 3.05 ms ±19%, baseline | 2.87 ms ±18%, baseline | 3.22 ms ±18%, baseline |
| parse 2026-12-30T12:00:00 | `datetime.fromisoformat(text)` | 65.1 µs ±4%, 46.86× faster | 71 µs ±22%, 40.37× faster | 70.9 µs ±2%, 45.33× faster |
| parse 30/Dec/2026:12:00:00 | `datetime.strptime(text, format)` | 3.45 ms ±24%, baseline | 3.54 ms ±21%, baseline | 3.46 ms ±15%, baseline |
| parse 30/Dec/2026:12:00:00 | `rearrange for datetime.fromisoformat` | 243 µs ±5%, 14.17× faster | 253 µs ±18%, 14.00× faster | 269 µs ±9%, 12.88× faster |
| parse 30/Dec/2026:12:00:00 | `slices and int() for datetime()` | 417 µs ±29%, 8.28× faster | 360 µs ±25%, 9.85× faster | 403 µs ±14%, 8.58× faster |
| write | `moment.strftime(format)` | 1.32 ms ±19%, baseline | 1.26 ms ±26%, baseline | 1.2 ms ±19%, baseline |
| write | `moment.isoformat(timespec="seconds")` | 386 µs ±24%, 3.43× faster | 324 µs ±19%, 3.89× faster | 333 µs ±18%, 3.59× faster |
| count by hour | `strftime for each, then count` | 1.13 ms ±6%, baseline | 1.24 ms ±21%, baseline | 1.22 ms ±20%, baseline |
| count by hour | `count (date, hour), then format` | 133 µs ±27%, 8.44× faster | 105 µs ±10%, 11.83× faster | 138 µs ±25%, 8.86× faster |
| count by hour | `count text[:13], without parsing` | 68.5 µs ±15%, 16.44× faster | 64.5 µs ±15%, 19.29× faster | 84.7 µs ±19%, 14.42× faster |

The 1,000 records of "count by hour" are spread over 24 hours. Three earlier runs gave 39.43× to 44.54× for `fromisoformat`.

## Sources

- [`datetime.fromisoformat`](https://docs.python.org/3.15/library/datetime.html#datetime.datetime.fromisoformat)

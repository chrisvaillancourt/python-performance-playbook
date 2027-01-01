# io/timestamps

## Finished 2026-12-30 09:09 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| parse | `datetime.strptime(text, format)` | 3.34 ms ±19%, baseline | 3.82 ms ±23%, baseline | 3.53 ms ±22%, baseline |
| parse | `datetime.fromisoformat(text)` | 73.8 µs ±21%, 45.28× faster | 84.3 µs ±28%, 45.31× faster | 85.2 µs ±24%, 41.44× faster |
| write | `moment.strftime(format)` | 1.13 ms ±13%, baseline | 1.11 ms ±6%, baseline | 1.28 ms ±17%, baseline |
| write | `moment.isoformat()` | 274 µs ±3%, 4.13× faster | 295 µs ±20%, 3.75× faster | 322 µs ±22%, 3.98× faster |
| count by hour | `strftime for each, then count` | 1.12 ms ±11%, baseline | 1.07 ms ±2%, baseline | 1.36 ms ±21%, baseline |
| count by hour | `count (date, hour), then format` | 138 µs ±30%, 8.10× faster | 106 µs ±5%, 10.06× faster | 128 µs ±14%, 10.62× faster |

## Finished 2026-12-30 09:39 UTC. This is the table in the note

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

## Finished 2026-12-30 11:46 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| parse | `datetime.strptime(text, format)` | 3.51 ms ±21%, baseline | 2.73 ms ±7%, baseline | 3.57 ms ±20%, baseline |
| parse | `datetime.fromisoformat(text)` | 79.9 µs ±25%, 43.93× faster | 82.4 µs ±28%, 33.15× faster | 80.2 µs ±21%, 44.46× faster |
| write | `moment.strftime(format)` | 1.23 ms ±15%, baseline | 1.16 ms ±15%, baseline | 1.24 ms ±16%, baseline |
| write | `moment.isoformat()` | 346 µs ±21%, 3.55× faster | 293 µs ±8%, 3.97× faster | 340 µs ±20%, 3.65× faster |
| count by hour | `strftime for each, then count` | 1.43 ms ±16%, baseline | 1.34 ms ±20%, baseline | 1.14 ms ±3%, baseline |
| count by hour | `count (date, hour), then format` | 131 µs ±22%, 10.90× faster | 138 µs ±26%, 9.70× faster | 124 µs ±17%, 9.16× faster |
| count by hour | `count isoformat(" ", "hours")` | 323 µs ±25%, 4.42× faster | 327 µs ±21%, 4.10× faster | 262 µs ±2%, 4.35× faster |
| count by hour | `count text[:13], without parsing` | 75 µs ±19%, 19.02× faster | 79.5 µs ±25%, 16.87× faster | 85 µs ±20%, 13.39× faster |

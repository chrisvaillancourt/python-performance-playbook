# numbers/statistics

## Finished 2026-12-30 10:10 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| mean | `statistics.mean` | 351 µs ±21%, baseline | 357 µs ±19%, baseline | 339 µs ±18%, baseline |
| mean | `statistics.fmean` | 10.1 µs ±25%, 34.91× faster | 10.9 µs ±21%, 32.68× faster | 9.52 µs ±26%, 35.63× faster |
| mean | `math.fsum(xs) / len(xs)` | 8.32 µs ±18%, 42.24× faster | 9.89 µs ±23%, 36.05× faster | 8.38 µs ±19%, 40.48× faster |
| standard deviation | `statistics.stdev` | 462 µs ±21%, baseline | 607 µs ±26%, baseline | 501 µs ±17%, baseline |
| standard deviation | `a comprehension and math.fsum` | 76.2 µs ±17%, 6.06× faster | 89.1 µs ±23%, 6.82× faster | 104 µs ±28%, 4.81× faster |
| p50, p95 and p99 | `statistics.quantiles(xs, n=100)` | 67 µs ±17%, baseline | 62.9 µs ±15%, baseline | 72.5 µs ±17%, baseline |
| p50, p95 and p99 | `sort once, compute three` | 60.7 µs ±16%, within noise | 59.5 µs ±18%, within noise | 52.7 µs ±2%, 1.38× faster |

## Finished 2026-12-30 12:26 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| mean | `statistics.mean` | 322 µs ±14%, baseline |
| mean | `statistics.fmean` | 9.38 µs ±20%, 34.37× faster |
| mean | `math.fsum(xs) / len(xs)` | 7.89 µs ±3%, 40.84× faster |
| standard deviation | `statistics.stdev` | 409 µs ±5%, baseline |
| standard deviation | `a comprehension and math.fsum` | 79.5 µs ±18%, 5.15× faster |
| p50, p95 and p99 | `statistics.quantiles(xs, n=100)` | 65 µs ±12%, baseline |
| p50, p95 and p99 | `sort once, compute three` | 54.7 µs ±12%, within noise |

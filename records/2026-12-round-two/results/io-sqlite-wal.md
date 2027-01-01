# io/sqlite-wal

## Finished 2026-12-30 07:47 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| 500 commits of 1 row | `default` | 226 ms ±7%, baseline |
| 500 commits of 1 row | `synchronous=OFF, for comparison` | 8.02 ms ±6%, 28.21× faster |
| 500 commits of 1 row | `journal_mode=WAL` | 29.4 ms ±13%, 7.69× faster |
| 500 commits of 1 row | `WAL and synchronous=NORMAL` | 3.76 ms ±25%, 60.21× faster |
| 50 commits of 10 rows | `default` | 21.3 ms ±9%, baseline |
| 50 commits of 10 rows | `synchronous=OFF, for comparison` | 1.01 ms ±3%, 21.15× faster |
| 50 commits of 10 rows | `journal_mode=WAL` | 3.44 ms ±12%, 6.20× faster |
| 50 commits of 10 rows | `WAL and synchronous=NORMAL` | 672 µs ±9%, 31.74× faster |
| 5 commits of 100 rows | `default` | 2.58 ms ±29%, baseline |
| 5 commits of 100 rows | `synchronous=OFF, for comparison` | 301 µs ±13%, 8.59× faster |
| 5 commits of 100 rows | `journal_mode=WAL` | 568 µs ±7%, 4.55× faster |
| 5 commits of 100 rows | `WAL and synchronous=NORMAL` | 300 µs ±6%, 8.62× faster |

## Finished 2026-12-30 09:41 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| 500 commits of 1 row | `default` | 237 ms ±12%, baseline |
| 500 commits of 1 row | `synchronous=OFF, for comparison` | 8.75 ms ±13%, 27.09× faster |
| 500 commits of 1 row | `journal_mode=WAL` | 30.4 ms ±26%, 7.80× faster |
| 500 commits of 1 row | `WAL and synchronous=NORMAL` | 3.87 ms ±8%, 61.25× faster |
| 500 commits of 1 row | `WAL and synchronous=OFF, for comparison` | 2.14 ms ±14%, 110.72× faster |
| 50 commits of 10 rows | `default` | 20 ms ±9%, baseline |
| 50 commits of 10 rows | `synchronous=OFF, for comparison` | 1.25 ms ±20%, 15.98× faster |
| 50 commits of 10 rows | `journal_mode=WAL` | 3.19 ms ±9%, 6.28× faster |
| 50 commits of 10 rows | `WAL and synchronous=NORMAL` | 673 µs ±7%, 29.80× faster |
| 50 commits of 10 rows | `WAL and synchronous=OFF, for comparison` | 443 µs ±11%, 45.28× faster |
| 5 commits of 100 rows | `default` | 2.62 ms ±9%, baseline |
| 5 commits of 100 rows | `synchronous=OFF, for comparison` | 312 µs ±14%, 8.42× faster |
| 5 commits of 100 rows | `journal_mode=WAL` | 565 µs ±6%, 4.65× faster |
| 5 commits of 100 rows | `WAL and synchronous=NORMAL` | 310 µs ±7%, 8.47× faster |
| 5 commits of 100 rows | `WAL and synchronous=OFF, for comparison` | 256 µs ±20%, 10.23× faster |

## Finished 2026-12-30 12:21 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| 500 commits of 1 row | `default` | 219 ms ±6%, baseline |
| 500 commits of 1 row | `synchronous=OFF, for comparison` | 7.96 ms ±1%, 27.54× faster |
| 500 commits of 1 row | `journal_mode=WAL` | 29.5 ms ±3%, 7.42× faster |
| 500 commits of 1 row | `WAL and synchronous=NORMAL` | 3.86 ms ±9%, 56.74× faster |
| 500 commits of 1 row | `WAL and synchronous=OFF, for comparison` | 2.25 ms ±19%, 97.20× faster |
| 50 commits of 10 rows | `default` | 21.4 ms ±7%, baseline |
| 50 commits of 10 rows | `synchronous=OFF, for comparison` | 1.03 ms ±2%, 20.75× faster |
| 50 commits of 10 rows | `journal_mode=WAL` | 3.32 ms ±8%, 6.44× faster |
| 50 commits of 10 rows | `WAL and synchronous=NORMAL` | 680 µs ±8%, 31.43× faster |
| 50 commits of 10 rows | `WAL and synchronous=OFF, for comparison` | 446 µs ±11%, 47.87× faster |
| 5 commits of 100 rows | `default` | 2.71 ms ±5%, baseline |
| 5 commits of 100 rows | `synchronous=OFF, for comparison` | 290 µs ±2%, 9.35× faster |
| 5 commits of 100 rows | `journal_mode=WAL` | 593 µs ±9%, 4.56× faster |
| 5 commits of 100 rows | `WAL and synchronous=NORMAL` | 319 µs ±7%, 8.50× faster |
| 5 commits of 100 rows | `WAL and synchronous=OFF, for comparison` | 243 µs ±3%, 11.14× faster |

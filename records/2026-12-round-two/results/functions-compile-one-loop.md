# functions/compile-one-loop

## Finished 2026-12-30 07:45 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| edit distance, two 150-letter words | `plain Python` | 1.76 ms ±1%, baseline | 1.43 ms ±5%, baseline | 1.89 ms ±0%, baseline |
| edit distance, two 150-letter words | `plain Python, tuned` | 1.02 ms ±0%, 1.73× faster | 631 µs ±1%, 2.26× faster | 1.12 ms ±0%, 1.68× faster |
| edit distance, two 150-letter words | `mypyc, unchanged` | 1.65 ms ±1%, 1.07× faster | 1.65 ms ±1%, 1.15× slower | 2.1 ms ±1%, 1.11× slower |
| edit distance, two 150-letter words | `mypyc, typed` | 252 µs ±1%, 6.99× faster | 251 µs ±1%, 5.67× faster | 490 µs ±1%, 3.86× faster |
| edit distance, two 150-letter words | `Cython, unchanged` | 1.06 ms ±1%, 1.65× faster | 1.06 ms ±0%, 1.34× faster | 1.29 ms ±3%, 1.47× faster |
| edit distance, two 150-letter words | `Cython, typed` | 23.3 µs ±0%, 75.59× faster | 23.3 µs ±0%, 61.29× faster | 24 µs ±11%, 78.85× faster |
| edit distance, two 150-letter words | `Numba` | 18.3 µs ±0%, 96.08× faster | 18.3 µs ±1%, 77.81× faster | not available |
| edit distance, two 150-letter words | `C with cffi` | 19.1 µs ±1%, 92.12× faster | 19.1 µs ±0%, 74.67× faster | 19.1 µs ±0%, 99.12× faster |
| edit distance, two 150-letter words | `C with ctypes` | 19.6 µs ±6%, 89.58× faster | 19.5 µs ±1%, 72.95× faster | 19.6 µs ±1%, 96.46× faster |
| largest drop in 10,000 prices | `plain Python` | 158 µs ±1%, baseline | 94.2 µs ±4%, baseline | 198 µs ±0%, baseline |
| largest drop in 10,000 prices | `mypyc, unchanged` | 24.2 µs ±1%, 6.55× faster | 24.4 µs ±1%, 3.86× faster | 38.3 µs ±2%, 5.16× faster |
| largest drop in 10,000 prices | `Cython, unchanged` | 23.7 µs ±0%, 6.68× faster | 23.8 µs ±1%, 3.95× faster | 48.4 µs ±4%, 4.08× faster |
| largest drop in 10,000 prices | `Cython, typed` | 13 µs ±1%, 12.15× faster | 13.2 µs ±2%, 7.14× faster | 13.1 µs ±1%, 15.11× faster |
| largest drop in 10,000 prices | `Cython, typed, from a list` | 118 µs ±0%, 1.34× faster | 119 µs ±6%, 1.27× slower | 127 µs ±0%, 1.56× faster |
| largest drop in 10,000 prices | `NumPy` | 43.5 µs ±3%, 3.65× faster | 44.2 µs ±2%, 2.13× faster | 42.9 µs ±1%, 4.61× faster |
| largest drop in 10,000 prices | `NumPy, from a list` | 232 µs ±1%, 1.47× slower | 233 µs ±1%, 2.47× slower | 243 µs ±1%, 1.23× slower |
| largest drop in 10,000 prices | `Numba` | 6.16 µs ±0%, 25.74× faster | 6.15 µs ±0%, 15.31× faster | not available |
| largest drop in 10,000 prices | `C with cffi` | 13.3 µs ±0%, 11.94× faster | 13.3 µs ±0%, 7.10× faster | 13.3 µs ±0%, 14.90× faster |
| largest drop in 10,000 prices | `C with ctypes` | 13.4 µs ±0%, 11.78× faster | 13.4 µs ±0%, 7.01× faster | 13.4 µs ±0%, 14.73× faster |
| 1,000 calls of a tiny function | `plain Python` | 34.5 µs ±12%, baseline | 24.9 µs ±0%, baseline | 37.9 µs ±12%, baseline |
| 1,000 calls of a tiny function | `plain Python, written inline` | 22.6 µs ±1%, 1.52× faster | 15.1 µs ±0%, 1.64× faster | 25.2 µs ±2%, 1.50× faster |
| 1,000 calls of a tiny function | `mypyc, unchanged` | 34.7 µs ±16%, within noise | 26.1 µs ±0%, 1.05× slower | 38.1 µs ±18%, within noise |
| 1,000 calls of a tiny function | `Cython, typed` | 28.4 µs ±1%, 1.21× faster | 25.1 µs ±1%, within noise | 35.3 µs ±12%, within noise |
| 1,000 calls of a tiny function | `Numba` | 111 µs ±1%, 3.21× slower | 106 µs ±0%, 4.28× slower | not available |
| 1,000 calls of a tiny function | `C with cffi` | 99.2 µs ±11%, 2.88× slower | 91.8 µs ±0%, 3.69× slower | 69.2 µs ±3%, 1.83× slower |
| 1,000 calls of a tiny function | `C with ctypes` | 464 µs ±0%, 13.46× slower | 461 µs ±0%, 18.55× slower | 477 µs ±0%, 12.60× slower |

## Finished 2026-12-30 12:20 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| edit distance, two 150-letter words | `plain Python` | 2.65 ms ±23%, baseline |
| edit distance, two 150-letter words | `plain Python, tuned` | 1.33 ms ±23%, 1.99× faster |
| edit distance, two 150-letter words | `mypyc, unchanged` | 2.04 ms ±23%, within noise |
| edit distance, two 150-letter words | `mypyc, typed` | 315 µs ±23%, 8.43× faster |
| edit distance, two 150-letter words | `Cython, unchanged` | 1.3 ms ±21%, 2.04× faster |
| edit distance, two 150-letter words | `Cython, typed` | 28.1 µs ±21%, 94.50× faster |
| edit distance, two 150-letter words | `Numba` | 19.7 µs ±15%, 134.81× faster |
| edit distance, two 150-letter words | `C with cffi` | 19.6 µs ±6%, 135.39× faster |
| edit distance, two 150-letter words | `C with ctypes` | 21.5 µs ±21%, 123.51× faster |
| largest drop in 10,000 prices | `plain Python` | 165 µs ±9%, baseline |
| largest drop in 10,000 prices | `mypyc, unchanged` | 27.9 µs ±25%, 5.93× faster |
| largest drop in 10,000 prices | `Cython, unchanged` | 24.1 µs ±1%, 6.86× faster |
| largest drop in 10,000 prices | `Cython, typed` | 13.2 µs ±2%, 12.56× faster |
| largest drop in 10,000 prices | `Cython, typed, from a list` | 119 µs ±2%, 1.38× faster |
| largest drop in 10,000 prices | `NumPy` | 44.7 µs ±2%, 3.70× faster |
| largest drop in 10,000 prices | `NumPy, from a list` | 235 µs ±2%, 1.42× slower |
| largest drop in 10,000 prices | `Numba` | 6.49 µs ±12%, 25.50× faster |
| largest drop in 10,000 prices | `C with cffi` | 13.3 µs ±1%, 12.41× faster |
| largest drop in 10,000 prices | `C with ctypes` | 13.6 µs ±3%, 12.13× faster |
| 1,000 calls of a tiny function | `plain Python` | 36 µs ±16%, baseline |
| 1,000 calls of a tiny function | `plain Python, written inline` | 24.3 µs ±18%, 1.48× faster |
| 1,000 calls of a tiny function | `mypyc, unchanged` | 33.4 µs ±1%, within noise |
| 1,000 calls of a tiny function | `Cython, typed` | 28.5 µs ±3%, 1.26× faster |
| 1,000 calls of a tiny function | `Numba` | 111 µs ±1%, 3.08× slower |
| 1,000 calls of a tiny function | `C with cffi` | 100 µs ±8%, 2.77× slower |
| 1,000 calls of a tiny function | `C with ctypes` | 476 µs ±3%, 13.22× slower |

# collections/memory-order

## Finished 2026-12-30 09:05 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records | `records in the order they were made` | 12.7 µs ±1%, baseline | 8.78 µs ±2%, baseline | 15.6 µs ±4%, baseline |
| 1,000 records | `the same records, shuffled` | 13.2 µs ±2%, 1.04× slower | 8.99 µs ±11%, within noise | 27 µs ±18%, 1.73× slower |
| 1,000 records | `a list with only the numbers` | 12.3 µs ±26%, within noise | 8.92 µs ±30%, within noise | 13.1 µs ±2%, 1.19× faster |
| 100,000 records | `records in the order they were made` | 1.31 ms ±1%, baseline | 1.08 ms ±22%, baseline | 1.66 ms ±7%, baseline |
| 100,000 records | `the same records, shuffled` | 2.91 ms ±7%, 2.22× slower | 2.45 ms ±32%, 2.27× slower | 5.1 ms ±59%, 3.07× slower |
| 100,000 records | `a list with only the numbers` | 1.12 ms ±3%, 1.17× faster | 796 µs ±21%, within noise | 1.34 ms ±1%, 1.24× faster |
| total by user, 1,000 records | `an object for each, grouped, then added up` | 128 µs ±2%, baseline | 129 µs ±9%, baseline | 201 µs ±36%, baseline |
| total by user, 1,000 records | `added up while reading` | 38 µs ±2%, 3.38× faster | 57.7 µs ±14%, 2.23× faster | 52.6 µs ±17%, 3.82× faster |
| total by user, 100,000 records | `an object for each, grouped, then added up` | 72.6 ms ±23%, baseline | 84 ms ±26%, baseline | 108 ms ±31%, baseline |
| total by user, 100,000 records | `added up while reading` | 10.4 ms ±34%, 7.00× faster | 11.1 ms ±6%, 7.57× faster | 13.8 ms ±27%, 7.79× faster |
| 1,000,000 records | `records in the order they were made` | 19.1 ms ±3%, baseline | 20.4 ms ±10%, baseline | 33.3 ms ±4%, baseline |
| 1,000,000 records | `the same records, shuffled` | 120 ms ±3%, 6.28× slower | 127 ms ±24%, 6.24× slower | 139 ms ±6%, 4.18× slower |
| 1,000,000 records | `a list with only the numbers` | 13.5 ms ±3%, 1.41× faster | 12.1 ms ±6%, 1.68× faster | 18.2 ms ±4%, 1.83× faster |

## Finished 2026-12-30 11:09 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records | `records in the order they were made` | 13.6 µs ±11%, baseline | 10.8 µs ±25%, baseline | 19.4 µs ±28%, baseline |
| 1,000 records | `the same records, shuffled` | 13.3 µs ±3%, within noise | 11.5 µs ±25%, within noise | 19.5 µs ±22%, within noise |
| 1,000 records | `a list with only the numbers` | 12.5 µs ±27%, within noise | 7.4 µs ±4%, 1.46× faster | 15.9 µs ±31%, within noise |
| 100,000 records | `records in the order they were made` | 1.53 ms ±18%, baseline | 1.07 ms ±20%, baseline | 1.74 ms ±17%, baseline |
| 100,000 records | `the same records, shuffled` | 2.94 ms ±4%, 1.92× slower | 2.58 ms ±34%, 2.41× slower | 11.1 ms ±77%, 6.40× slower |
| 100,000 records | `a list with only the numbers` | 1.21 ms ±22%, within noise | 767 µs ±15%, within noise | 1.56 ms ±25%, within noise |
| total by user, 1,000 records | `an object for each, grouped, then added up` | 132 µs ±6%, baseline | 123 µs ±3%, baseline | 207 µs ±15%, baseline |
| total by user, 1,000 records | `the same with gc.disable()` | 130 µs ±1%, within noise | 201 µs ±24%, 1.63× slower | 245 µs ±18%, within noise |
| total by user, 1,000 records | `added up while reading` | 37.5 µs ±1%, 3.51× faster | 55.6 µs ±23%, 2.22× faster | 58.2 µs ±22%, 3.55× faster |
| total by user, 100,000 records | `an object for each, grouped, then added up` | 73.8 ms ±20%, baseline | 80.7 ms ±26%, baseline | 127 ms ±18%, baseline |
| total by user, 100,000 records | `the same with gc.disable()` | 53.4 ms ±5%, 1.38× faster | 62.5 ms ±29%, within noise | 85.3 ms ±9%, 1.49× faster |
| total by user, 100,000 records | `added up while reading` | 7.73 ms ±4%, 9.55× faster | 16.7 ms ±39%, 4.82× faster | 17.1 ms ±23%, 7.43× faster |
| 1,000,000 records | `records in the order they were made` | 20.1 ms ±15%, baseline | 18.7 ms ±7%, baseline | 34.9 ms ±8%, baseline |
| 1,000,000 records | `the same records, shuffled` | 141 ms ±30%, 7.03× slower | 97 ms ±12%, 5.17× slower | 217 ms ±21%, 6.23× slower |
| 1,000,000 records | `a list with only the numbers` | 14.3 ms ±14%, 1.40× faster | 13.3 ms ±14%, 1.41× faster | 22.1 ms ±13%, 1.58× faster |

## Finished 2026-12-30 12:16 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records | `records in the order they were made` | 13.5 µs ±14%, baseline | 9.88 µs ±12%, baseline | 16 µs ±4%, baseline |
| 1,000 records | `the same records, shuffled` | 15.6 µs ±24%, within noise | 9.66 µs ±15%, within noise | 18.4 µs ±26%, within noise |
| 1,000 records | `a list with only the numbers` | 12.7 µs ±20%, within noise | 7.93 µs ±13%, within noise | 15.3 µs ±23%, within noise |
| 100,000 records | `records in the order they were made` | 1.38 ms ±8%, baseline | 1.26 ms ±17%, baseline | 1.75 ms ±20%, baseline |
| 100,000 records | `the same records, shuffled` | 3.18 ms ±34%, 2.31× slower | 2.86 ms ±28%, 2.27× slower | 4.01 ms ±16%, 2.29× slower |
| 100,000 records | `a list with only the numbers` | 1.15 ms ±6%, 1.20× faster | 786 µs ±6%, 1.60× faster | 1.43 ms ±10%, within noise |
| total by user, 1,000 records | `an object for each, grouped, then added up` | 152 µs ±21%, baseline | 151 µs ±27%, baseline | 213 µs ±21%, baseline |
| total by user, 1,000 records | `the same with gc.disable()` | 149 µs ±23%, within noise | 158 µs ±24%, within noise | 172 µs ±2%, within noise |
| total by user, 1,000 records | `added up while reading` | 49.5 µs ±30%, 3.07× faster | 56.9 µs ±14%, 2.66× faster | 56.4 µs ±14%, 3.77× faster |
| total by user, 100,000 records | `an object for each, grouped, then added up` | 78.6 ms ±23%, baseline | 79.6 ms ±24%, baseline | 120 ms ±16%, baseline |
| total by user, 100,000 records | `the same with gc.disable()` | 58 ms ±9%, within noise | 52.4 ms ±17%, within noise | 75.5 ms ±9%, 1.59× faster |
| total by user, 100,000 records | `added up while reading` | 8.21 ms ±6%, 9.57× faster | 12.8 ms ±23%, 6.20× faster | 11.9 ms ±4%, 10.10× faster |
| 1,000,000 records | `records in the order they were made` | 20 ms ±7%, baseline | 17 ms ±8%, baseline | 32.5 ms ±6%, baseline |
| 1,000,000 records | `the same records, shuffled` | 138 ms ±18%, 6.91× slower | 93.4 ms ±5%, 5.48× slower | 162 ms ±30%, 4.98× slower |
| 1,000,000 records | `a list with only the numbers` | 15.6 ms ±9%, 1.29× faster | 11.5 ms ±6%, 1.48× faster | 23.6 ms ±17%, 1.38× faster |

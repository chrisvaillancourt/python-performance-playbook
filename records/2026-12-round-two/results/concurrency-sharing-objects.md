# concurrency/sharing-objects

## Finished 2026-12-30 07:19 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| read floats from a list | `1 thread` | 11.4 ms ±5%, baseline | 14.7 ms ±1%, baseline |
| read floats from a list | `4 threads, the same objects` | 12.2 ms ±1%, 1.06× slower | 97.8 ms ±21%, 6.66× slower |
| read floats from a list | `4 threads, each makes its own` | 12.2 ms ±1%, 1.07× slower | 6.75 ms ±21%, 2.17× faster |
| read strings from a list | `1 thread` | 11.3 ms ±0%, baseline | 14.7 ms ±1%, baseline |
| read strings from a list | `4 threads, the same objects` | 12.4 ms ±2%, 1.09× slower | 112 ms ±20%, 7.63× slower |
| read strings from a list | `4 threads, each makes its own` | 12.5 ms ±2%, 1.10× slower | 5.93 ms ±21%, 2.48× faster |
| read instances from a list | `1 thread` | 11.5 ms ±7%, baseline | 14.7 ms ±1%, baseline |
| read instances from a list | `4 threads, the same objects` | 12.7 ms ±4%, within noise | 113 ms ±14%, 7.74× slower |
| read instances from a list | `4 threads, each makes its own` | 12.5 ms ±4%, within noise | 6.13 ms ±22%, 2.39× faster |
| call a handler | `1 thread, HANDLERS[name](x)` | 5.42 ms ±13%, baseline | 5.73 ms ±0%, baseline |
| call a handler | `4 threads, HANDLERS[name](x)` | 6.15 ms ±3%, within noise | 28 ms ±8%, 4.89× slower |
| call a handler | `4 threads, a tuple of functions` | 5.66 ms ±6%, within noise | 2.26 ms ±22%, 2.54× faster |
| call a handler | `4 threads, if name == ...` | 5.75 ms ±3%, within noise | 2.17 ms ±16%, 2.64× faster |
| call a handler | `4 threads, PyUnstable_SetImmortal` | 6.26 ms ±3%, within noise | 28.4 ms ±8%, 4.95× slower |
| look up a name in a dict | `1 thread` | 2.82 ms ±2%, baseline | 4.04 ms ±7%, baseline |
| look up a name in a dict | `4 threads` | 3.48 ms ±4%, 1.23× slower | 13.9 ms ±8%, 3.45× slower |
| look up a name in a dict | `1 thread, keys interned` | 2.8 ms ±2%, within noise | 3.45 ms ±3%, 1.17× faster |
| look up a name in a dict | `4 threads, keys interned` | 3.49 ms ±6%, 1.24× slower | 2.01 ms ±15%, 2.01× faster |
| find a name in a set | `1 thread` | 2.63 ms ±19%, baseline | 4.28 ms ±4%, baseline |
| find a name in a set | `4 threads` | 3.04 ms ±1%, within noise | 12.9 ms ±9%, 3.01× slower |
| find a name in a set | `4 threads, names interned` | 3.05 ms ±1%, within noise | 1.76 ms ±10%, 2.44× faster |
| find a name in a set | `4 threads, frozenset` | 4.35 ms ±5%, 1.66× slower | 1.79 ms ±16%, 2.40× faster |
| settings from json.loads | `1 thread, SETTINGS["limit"]` | 3.19 ms ±2%, baseline | 4.06 ms ±7%, baseline |
| settings from json.loads | `4 threads, SETTINGS["limit"]` | 4.01 ms ±7%, 1.26× slower | 11.6 ms ±9%, 2.84× slower |
| settings from json.loads | `4 threads, keys interned` | 3.44 ms ±5%, 1.08× slower | 1.31 ms ±8%, 3.09× faster |
| add a global float | `1 thread` | 3.03 ms ±1%, baseline | 3.5 ms ±1%, baseline |
| add a global float | `4 threads` | 3.7 ms ±2%, 1.22× slower | 18.8 ms ±9%, 5.37× slower |
| add a global float | `4 threads, copied to a local first` | 3.26 ms ±3%, 1.08× slower | 1.23 ms ±6%, 2.85× faster |
| add up 1,000 instances | `1 thread, which made them` | 2.63 ms ±0%, baseline | 3.12 ms ±1%, baseline |
| add up 1,000 instances | `1 thread, made by another` | 2.63 ms ±1%, within noise | 4.28 ms ±1%, 1.37× slower |
| add up 1,000 instances | `4 threads, a quarter each` | 3.27 ms ±3%, 1.25× slower | 1.74 ms ±8%, 1.80× faster |
| add up 1,000 instances | `4 threads, all of them` | 3.35 ms ±4%, 1.27× slower | 4.09 ms ±5%, 1.31× slower |

## Finished 2026-12-30 07:30 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| read floats from a list | `1 thread` | 11.4 ms ±2%, baseline | 14.8 ms ±3%, baseline |
| read floats from a list | `4 threads, the same objects` | 12.5 ms ±3%, 1.10× slower | 123 ms ±16%, 8.31× slower |
| read floats from a list | `4 threads, each makes its own` | 12.5 ms ±3%, 1.10× slower | 5.22 ms ±16%, 2.83× faster |
| read strings from a list | `1 thread` | 11.8 ms ±11%, baseline | 14.9 ms ±3%, baseline |
| read strings from a list | `4 threads, the same objects` | 12.5 ms ±2%, within noise | 135 ms ±17%, 9.06× slower |
| read strings from a list | `4 threads, each makes its own` | 12.9 ms ±5%, within noise | 5.15 ms ±18%, 2.89× faster |
| read instances from a list | `1 thread` | 11.5 ms ±6%, baseline | 14.6 ms ±0%, baseline |
| read instances from a list | `4 threads, the same objects` | 12.7 ms ±4%, 1.10× slower | 147 ms ±10%, 10.06× slower |
| read instances from a list | `4 threads, each makes its own` | 12.6 ms ±4%, within noise | 4.74 ms ±15%, 3.09× faster |
| read instances from a list | `4 threads, PyUnstable_SetImmortal` | 11.4 ms ±4%, within noise | 8.14 ms ±4%, 1.80× faster |
| call a handler | `1 thread, HANDLERS[name](x)` | 5.25 ms ±1%, baseline | 5.72 ms ±1%, baseline |
| call a handler | `4 threads, HANDLERS[name](x)` | 5.96 ms ±2%, 1.14× slower | 29.6 ms ±11%, 5.17× slower |
| call a handler | `4 threads, a tuple of functions` | 5.47 ms ±2%, 1.04× slower | 1.73 ms ±11%, 3.30× faster |
| call a handler | `4 threads, if name == ...` | 5.74 ms ±2%, 1.09× slower | 1.73 ms ±5%, 3.31× faster |
| look up a name in a dict | `1 thread` | 2.83 ms ±3%, baseline | 3.96 ms ±5%, baseline |
| look up a name in a dict | `4 threads` | 3.73 ms ±8%, 1.32× slower | 13.3 ms ±8%, 3.35× slower |
| look up a name in a dict | `1 thread, keys interned` | 2.82 ms ±4%, within noise | 3.47 ms ±4%, 1.14× faster |
| look up a name in a dict | `4 threads, keys interned` | 3.56 ms ±4%, 1.26× slower | 1.34 ms ±5%, 2.95× faster |
| find a name in a set | `1 thread` | 2.78 ms ±24%, baseline | 4.23 ms ±3%, baseline |
| find a name in a set | `4 threads` | 3.15 ms ±3%, within noise | 11.7 ms ±10%, 2.78× slower |
| find a name in a set | `4 threads, names interned` | 3.11 ms ±2%, within noise | 2.09 ms ±19%, 2.02× faster |
| find a name in a set | `4 threads, frozenset` | 4.26 ms ±3%, 1.53× slower | 1.95 ms ±20%, 2.17× faster |
| settings from json.loads | `1 thread, SETTINGS["limit"]` | 3.18 ms ±0%, baseline | 4.01 ms ±1%, baseline |
| settings from json.loads | `4 threads, SETTINGS["limit"]` | 3.81 ms ±4%, 1.20× slower | 12.3 ms ±8%, 3.08× slower |
| settings from json.loads | `4 threads, keys interned` | 3.47 ms ±4%, 1.09× slower | 1.85 ms ±12%, 2.17× faster |
| add a global float | `1 thread` | 3.18 ms ±17%, baseline | 3.5 ms ±1%, baseline |
| add a global float | `4 threads` | 3.8 ms ±4%, within noise | 18.9 ms ±11%, 5.41× slower |
| add a global float | `4 threads, copied to a local first` | 3.35 ms ±4%, within noise | 1.41 ms ±12%, 2.47× faster |
| add up 1,000 instances | `1 thread, which made them` | 2.64 ms ±2%, baseline | 3.25 ms ±13%, baseline |
| add up 1,000 instances | `1 thread, made by another` | 2.66 ms ±4%, within noise | 4.3 ms ±1%, 1.32× slower |
| add up 1,000 instances | `4 threads, a quarter each` | 3.39 ms ±4%, 1.28× slower | 1.95 ms ±12%, 1.67× faster |
| add up 1,000 instances | `4 threads, all of them` | 3.37 ms ±4%, 1.28× slower | 3.55 ms ±8%, within noise |

## Finished 2026-12-30 10:41 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| read floats from a list | `1 thread` | 12.2 ms ±18%, baseline | 15.4 ms ±14%, baseline |
| read floats from a list | `4 threads, the same objects` | 13.1 ms ±5%, within noise | 118 ms ±18%, 7.69× slower |
| read floats from a list | `4 threads, each makes its own` | 12.9 ms ±4%, within noise | 7.39 ms ±17%, 2.08× faster |
| read strings from a list | `1 thread` | 11.5 ms ±7%, baseline | 15.5 ms ±14%, baseline |
| read strings from a list | `4 threads, the same objects` | 12.7 ms ±5%, within noise | 109 ms ±18%, 7.07× slower |
| read strings from a list | `4 threads, each makes its own` | 12.5 ms ±4%, within noise | 6.76 ms ±23%, 2.29× faster |
| read instances from a list | `1 thread` | 11.7 ms ±13%, baseline | 15.6 ms ±20%, baseline |
| read instances from a list | `4 threads, the same objects` | 13.4 ms ±11%, within noise | 120 ms ±16%, 7.69× slower |
| read instances from a list | `4 threads, each makes its own` | 13.2 ms ±9%, within noise | 6.02 ms ±23%, 2.60× faster |
| read instances from a list | `4 threads, PyUnstable_SetImmortal` | 11.9 ms ±4%, within noise | 8.96 ms ±9%, 1.75× faster |
| call a handler | `1 thread, HANDLERS[name](x)` | 5.41 ms ±8%, baseline | 5.95 ms ±13%, baseline |
| call a handler | `4 threads, HANDLERS[name](x)` | 6.37 ms ±4%, 1.18× slower | 19 ms ±9%, 3.20× slower |
| call a handler | `1 thread, a tuple of functions` | 4.62 ms ±9%, within noise | 4.76 ms ±1%, 1.25× faster |
| call a handler | `4 threads, a tuple of functions` | 5.6 ms ±7%, within noise | 1.74 ms ±10%, 3.42× faster |
| call a handler | `1 thread, if name == ...` | 4.51 ms ±17%, within noise | 4.51 ms ±1%, 1.32× faster |
| call a handler | `4 threads, if name == ...` | 5.24 ms ±9%, within noise | 1.79 ms ±16%, 3.32× faster |
| look up a name in a dict | `1 thread` | 2.97 ms ±20%, baseline | 4.08 ms ±7%, baseline |
| look up a name in a dict | `4 threads` | 4 ms ±14%, within noise | 14.4 ms ±8%, 3.52× slower |
| look up a name in a dict | `1 thread, keys interned` | 3.25 ms ±28%, within noise | 3.5 ms ±4%, 1.16× faster |
| look up a name in a dict | `4 threads, keys interned` | 3.65 ms ±5%, within noise | 1.63 ms ±18%, 2.50× faster |
| find a name in a set | `1 thread` | 2.8 ms ±27%, baseline | 4.27 ms ±3%, baseline |
| find a name in a set | `4 threads` | 3.35 ms ±6%, within noise | 12.2 ms ±10%, 2.86× slower |
| find a name in a set | `4 threads, names interned` | 3.29 ms ±7%, within noise | 2.45 ms ±13%, 1.75× faster |
| find a name in a set | `1 thread, frozenset` | 3.88 ms ±15%, within noise | 4.74 ms ±26%, within noise |
| find a name in a set | `4 threads, frozenset` | 4.54 ms ±6%, 1.62× slower | 2.51 ms ±12%, 1.70× faster |
| settings from json.loads | `1 thread, SETTINGS["limit"]` | 3.37 ms ±23%, baseline | 4.38 ms ±24%, baseline |
| settings from json.loads | `4 threads, SETTINGS["limit"]` | 3.87 ms ±3%, within noise | 13.1 ms ±8%, 2.99× slower |
| settings from json.loads | `4 threads, keys interned` | 3.44 ms ±3%, within noise | 1.86 ms ±18%, 2.36× faster |
| add a global float | `1 thread` | 3.04 ms ±1%, baseline | 3.96 ms ±25%, baseline |
| add a global float | `4 threads` | 3.76 ms ±3%, 1.24× slower | 20.6 ms ±9%, 5.20× slower |
| add a global float | `4 threads, copied to a local first` | 3.28 ms ±3%, 1.08× slower | 2.08 ms ±11%, 1.90× faster |
| add up 1,000 instances | `1 thread, which made them` | 2.75 ms ±17%, baseline | 3.3 ms ±10%, baseline |
| add up 1,000 instances | `1 thread, made by another` | 2.67 ms ±9%, within noise | 4.31 ms ±2%, 1.31× slower |
| add up 1,000 instances | `4 threads, a quarter each` | 3.6 ms ±7%, 1.31× slower | 2.02 ms ±12%, 1.64× faster |
| add up 1,000 instances | `4 threads, all of them` | 3.74 ms ±14%, 1.36× slower | 3.6 ms ±9%, within noise |

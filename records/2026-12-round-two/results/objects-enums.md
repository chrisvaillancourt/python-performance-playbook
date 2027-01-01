# objects/enums

## Finished 2026-12-30 09:57 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| is this order paid? | `text == PAID` | 14 µs ±19%, baseline | 8.58 µs ±13%, baseline | 15.4 µs ±2%, baseline |
| is this order paid? | `text == StatusText.PAID, a StrEnum` | 20.5 µs ±1%, 1.46× slower | 16.3 µs ±1%, 1.90× slower | 24.2 µs ±19%, 1.57× slower |
| is this order paid? | `status is Status.PAID` | 13.3 µs ±1%, within noise | 7.89 µs ±2%, within noise | 15.9 µs ±11%, within noise |
| is this order paid? | `status.value == 'paid'` | 67 µs ±17%, 4.78× slower | 56.5 µs ±15%, 6.59× slower | 69.9 µs ±15%, 4.54× slower |
| text to member | `Status(text)` | 127 µs ±18%, baseline | 115 µs ±3%, baseline | 139 µs ±13%, baseline |
| text to member | `Status[name]` | 35.2 µs ±12%, 3.60× faster | 27.9 µs ±3%, 4.13× faster | 42.7 µs ±15%, 3.26× faster |
| text to member | `BY_VALUE[text], a dict` | 21.3 µs ±3%, 5.94× faster | 18 µs ±10%, 6.40× faster | 27.5 µs ±11%, 5.06× faster |
| member to text | `status.value` | 68.4 µs ±1%, baseline | 64 µs ±19%, baseline | 77.7 µs ±15%, baseline |
| member to text | `status._value_` | 17.6 µs ±17%, 3.88× faster | 16.3 µs ±33%, 3.93× faster | 20.4 µs ±6%, 3.81× faster |
| test a flag | `BOTH & WRITE, integers` | 23.4 µs ±4%, baseline | 17.3 µs ±3%, baseline | 24.8 µs ±9%, baseline |
| test a flag | `READ_WRITE & Access.WRITE` | 295 µs ±19%, 12.62× slower | 267 µs ±3%, 15.42× slower | 307 µs ±16%, 12.41× slower |
| test a flag | `Access.WRITE in READ_WRITE` | 68.5 µs ±4%, 2.93× slower | 54.7 µs ±1%, 3.16× slower | 74.6 µs ±21%, 3.01× slower |
| combine two flags and test one | `READ | WRITE, integers` | 30 µs ±6%, baseline | 22.2 µs ±12%, baseline | 31.2 µs ±18%, baseline |
| combine two flags and test one | `Access.READ | Access.WRITE` | 595 µs ±19%, 19.84× slower | 541 µs ±11%, 24.38× slower | 599 µs ±19%, 19.17× slower |
| combine two flags and test one | `IntFlag` | 758 µs ±19%, 25.29× slower | 693 µs ±3%, 31.23× slower | 757 µs ±2%, 24.25× slower |

## Finished 2026-12-30 12:01 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| is this order paid? | `text == PAID` | 13.7 µs ±7%, baseline | 8.54 µs ±10%, baseline | 19.4 µs ±21%, baseline |
| is this order paid? | `text == StatusText.PAID, a StrEnum` | 20.8 µs ±6%, 1.52× slower | 16.3 µs ±1%, 1.90× slower | 26.5 µs ±18%, within noise |
| is this order paid? | `status is Status.PAID` | 14.5 µs ±18%, within noise | 7.83 µs ±1%, within noise | 16.5 µs ±10%, within noise |
| is this order paid? | `status.value == 'paid'` | 64.9 µs ±3%, 4.73× slower | 53.1 µs ±6%, 6.22× slower | 82.5 µs ±21%, 4.24× slower |
| text to member | `Status(text)` | 121 µs ±5%, baseline | 117 µs ±14%, baseline | 171 µs ±26%, baseline |
| text to member | `Status[name]` | 34.2 µs ±3%, 3.52× faster | 27.8 µs ±2%, 4.21× faster | 46.7 µs ±26%, 3.66× faster |
| text to member | `BY_VALUE[text], a dict` | 21.3 µs ±3%, 5.66× faster | 20.9 µs ±25%, 5.60× faster | 28.5 µs ±14%, 6.01× faster |
| member to text | `status.value` | 72.4 µs ±11%, baseline | 58.8 µs ±5%, baseline | 77.3 µs ±18%, baseline |
| member to text | `status._value_` | 19.1 µs ±26%, 3.79× faster | 16.3 µs ±27%, 3.60× faster | 20.4 µs ±8%, 3.78× faster |
| test a flag | `BOTH & WRITE, integers` | 12.7 µs ±14%, baseline | 8.62 µs ±7%, baseline | 13.6 µs ±3%, baseline |
| test a flag | `READ_WRITE & Access.WRITE` | 275 µs ±7%, 21.69× slower | 264 µs ±14%, 30.68× slower | 285 µs ±3%, 20.97× slower |
| test a flag | `Access.WRITE in READ_WRITE` | 56.5 µs ±3%, 4.45× slower | 47.3 µs ±6%, 5.49× slower | 64.9 µs ±22%, 4.78× slower |
| combine two flags and test one | `READ | WRITE, integers` | 19.1 µs ±7%, baseline | 12.8 µs ±1%, baseline | 20.5 µs ±17%, baseline |
| combine two flags and test one | `Access.READ | Access.WRITE` | 538 µs ±4%, 28.21× slower | 540 µs ±12%, 42.21× slower | 604 µs ±19%, 29.45× slower |
| combine two flags and test one | `IntFlag` | 690 µs ±5%, 36.15× slower | 784 µs ±18%, 61.28× slower | 859 µs ±22%, 41.92× slower |

## Finished 2026-12-30 12:27 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| is this order paid? | `text == PAID` | 13.7 µs ±4%, baseline |
| is this order paid? | `text == StatusText.PAID, a StrEnum` | 20.7 µs ±1%, 1.51× slower |
| is this order paid? | `status is Status.PAID` | 15.2 µs ±20%, within noise |
| is this order paid? | `status.value == 'paid'` | 72 µs ±18%, 5.25× slower |
| text to member | `Status(text)` | 129 µs ±8%, baseline |
| text to member | `Status[name]` | 40.5 µs ±26%, 3.19× faster |
| text to member | `BY_VALUE[text], a dict` | 21.8 µs ±8%, 5.93× faster |
| member to text | `status.value` | 83.3 µs ±28%, baseline |
| member to text | `status._value_` | 17.1 µs ±3%, 4.88× faster |
| test a flag | `BOTH & WRITE, integers` | 13.6 µs ±21%, baseline |
| test a flag | `READ_WRITE & Access.WRITE` | 281 µs ±7%, 20.70× slower |
| test a flag | `Access.WRITE in READ_WRITE` | 57.4 µs ±9%, 4.23× slower |
| combine two flags and test one | `READ | WRITE, integers` | 20.3 µs ±19%, baseline |
| combine two flags and test one | `Access.READ | Access.WRITE` | 567 µs ±13%, 27.96× slower |
| combine two flags and test one | `IntFlag` | 692 µs ±4%, 34.16× slower |

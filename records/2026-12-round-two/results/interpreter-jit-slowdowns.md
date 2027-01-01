# interpreter/jit-slowdowns

## Finished 2026-12-30 05:51 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run.

| Variant | default | default + JIT |
|---|---|---|
| `1 hot function` | 1.63 ms ±0%, baseline | 1.17 ms ±4%, 1.39× faster |
| `10 hot functions` | 1.51 ms ±0%, baseline | 1.32 ms ±1%, 1.15× faster |
| `30 hot functions` | 1.5 ms ±0%, baseline | 1.32 ms ±1%, 1.13× faster |
| `100 hot functions` | 1.5 ms ±0%, baseline | 1.94 ms ±1%, 1.29× slower |
| `300 hot functions` | 1.5 ms ±0%, baseline | 2.98 ms ±1%, 1.98× slower |

## Finished 2026-12-30 06:14 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT |
|---|---|---|---|
| the same work in more functions | `1 hot function` | 1.63 ms ±0%, baseline | 1.17 ms ±1%, 1.40× faster |
| the same work in more functions | `10 hot functions` | 1.52 ms ±0%, baseline | 1.33 ms ±1%, 1.14× faster |
| the same work in more functions | `30 hot functions` | 1.51 ms ±1%, baseline | 1.5 ms ±25%, within noise |
| the same work in more functions | `100 hot functions` | 1.51 ms ±1%, baseline | 1.95 ms ±1%, 1.30× slower |
| the same work in more functions | `300 hot functions` | 1.5 ms ±0%, baseline | 3.09 ms ±6%, 2.06× slower |
| 2,000 dict and list operations | `total += d[key]` | 34.7 µs ±0%, baseline | 46.1 µs ±19%, 1.33× slower |
| 2,000 dict and list operations | `total += d.get(key)` | 43.8 µs ±0%, baseline | 34 µs ±1%, 1.29× faster |
| 2,000 dict and list operations | `if key in d` | 35 µs ±0%, baseline | 23.4 µs ±1%, 1.50× faster |
| 2,000 dict and list operations | `d[key] = value` | 24.1 µs ±0%, baseline | 34 µs ±1%, 1.41× slower |
| 2,000 dict and list operations | `total += list[i]` | 27.8 µs ±1%, baseline | 19.1 µs ±1%, 1.46× faster |

## Finished 2026-12-30 10:32 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT |
|---|---|---|---|
| the same work in more functions | `1 hot function` | 1.75 ms ±26%, baseline | 1.15 ms ±5%, 1.51× faster |
| the same work in more functions | `10 hot functions` | 1.8 ms ±17%, baseline | 1.7 ms ±22%, within noise |
| the same work in more functions | `30 hot functions` | 1.93 ms ±21%, baseline | 1.85 ms ±21%, within noise |
| the same work in more functions | `100 hot functions` | 2.07 ms ±29%, baseline | 2.61 ms ±16%, within noise |
| the same work in more functions | `300 hot functions` | 2.07 ms ±27%, baseline | 3.95 ms ±12%, 1.90× slower |
| 2,000 dict and list operations | `total += d[key]` | 38.6 µs ±14%, baseline | 60.3 µs ±34%, within noise |
| 2,000 dict and list operations | `total += d.get(key)` | 61.3 µs ±27%, baseline | 46.5 µs ±30%, within noise |
| 2,000 dict and list operations | `if key in d` | 37 µs ±7%, baseline | 36 µs ±42%, within noise |
| 2,000 dict and list operations | `d[key] = value` | 27.7 µs ±27%, baseline | 37.4 µs ±19%, within noise |
| 2,000 dict and list operations | `total += list[i]` | 33.7 µs ±27%, baseline | 20.5 µs ±13%, 1.64× faster |

## Finished 2026-12-30 11:37 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT |
|---|---|---|---|
| the same work in more functions | `1 hot function` | 1.57 ms ±13%, baseline | 1.44 ms ±27%, within noise |
| the same work in more functions | `10 hot functions` | 1.76 ms ±29%, baseline | 1.92 ms ±18%, within noise |
| the same work in more functions | `30 hot functions` | 1.51 ms ±2%, baseline | 1.86 ms ±21%, within noise |
| the same work in more functions | `100 hot functions` | 1.53 ms ±2%, baseline | 2.49 ms ±21%, 1.63× slower |
| the same work in more functions | `300 hot functions` | 1.55 ms ±5%, baseline | 3.38 ms ±20%, 2.19× slower |
| 2,000 dict and list operations | `total += d[key]` | 35.9 µs ±6%, baseline | 44.2 µs ±10%, 1.23× slower |
| 2,000 dict and list operations | `total += d.get(key)` | 50.1 µs ±11%, baseline | 33.9 µs ±3%, 1.48× faster |
| 2,000 dict and list operations | `if key in d` | 39.5 µs ±10%, baseline | 25.5 µs ±24%, 1.55× faster |
| 2,000 dict and list operations | `d[key] = value` | 26.5 µs ±6%, baseline | 34.2 µs ±4%, 1.29× slower |
| 2,000 dict and list operations | `total += list[i]` | 35.9 µs ±15%, baseline | 19.3 µs ±3%, 1.86× faster |

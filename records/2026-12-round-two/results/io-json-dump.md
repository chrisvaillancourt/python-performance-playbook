# io/json-dump

## Finished 2026-12-30 09:07 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| one big document | `json.dump(records, file)` | 7.4 ms ±18%, baseline | 8.3 ms ±18%, baseline | 8.33 ms ±19%, baseline |
| one big document | `file.write(json.dumps(records))` | 1.17 ms ±7%, 6.33× faster | 1.23 ms ±14%, 6.73× faster | 1.49 ms ±24%, 5.58× faster |
| one line for each record | `json.dumps(record, separators=...)` | 4.26 ms ±18%, baseline | 4.3 ms ±29%, baseline | 4.66 ms ±16%, baseline |
| one line for each record | `one JSONEncoder(separators=...)` | 2.8 ms ±16%, 1.52× faster | 2.9 ms ±24%, within noise | 2.91 ms ±13%, 1.60× faster |
| read one line at a time | `json.loads(line, parse_float=Decimal)` | 5.1 ms ±18%, baseline | 5.08 ms ±21%, baseline | 5.03 ms ±16%, baseline |
| read one line at a time | `one JSONDecoder(parse_float=Decimal)` | 2.52 ms ±16%, 2.02× faster | 2.55 ms ±18%, 2.00× faster | 2.16 ms ±4%, 2.33× faster |

## Finished 2026-12-30 09:36 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| one big document | `json.dump(records, file)` | 6.61 ms ±5%, baseline | 6.71 ms ±7%, baseline | 7.89 ms ±20%, baseline |
| one big document | `file.write(json.dumps(records))` | 1.21 ms ±14%, 5.46× faster | 1.14 ms ±4%, 5.90× faster | 1.43 ms ±18%, 5.52× faster |
| one line for each record | `json.dumps(record, separators=...)` | 4.01 ms ±18%, baseline | 3.38 ms ±3%, baseline | 4.54 ms ±15%, baseline |
| one line for each record | `one JSONEncoder(separators=...)` | 2.53 ms ±3%, 1.58× faster | 2.36 ms ±2%, 1.44× faster | 2.92 ms ±15%, 1.56× faster |
| read one line at a time | `json.loads(line, parse_float=Decimal)` | 4.35 ms ±12%, baseline | 4.17 ms ±7%, baseline | 4.66 ms ±2%, baseline |
| read one line at a time | `one JSONDecoder(parse_float=Decimal)` | 2.29 ms ±11%, 1.90× faster | 2.55 ms ±21%, 1.64× faster | 2.27 ms ±18%, 2.05× faster |

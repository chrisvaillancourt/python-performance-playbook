# concurrency/uvloop

## Finished 2026-12-30 08:59 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| 10,000 tasks that yield once | `asyncio` | 36.4 ms ±4%, baseline | 44.2 ms ±2%, baseline |
| 10,000 tasks that yield once | `uvloop` | 25.6 ms ±15%, 1.42× faster | 31.7 ms ±13%, 1.40× faster |
| 10,000 tasks that sleep up to 9 ms | `asyncio` | 82 ms ±5%, baseline | 117 ms ±15%, baseline |
| 10,000 tasks that sleep up to 9 ms | `uvloop` | 52 ms ±12%, 1.58× faster | 81.9 ms ±25%, within noise |
| 10,000 echoes, Protocol | `asyncio` | 41.6 ms ±15%, baseline | 51.6 ms ±15%, baseline |
| 10,000 echoes, Protocol | `uvloop` | 32.2 ms ±7%, 1.29× faster | 35.5 ms ±13%, 1.45× faster |
| 10,000 echoes, streams | `asyncio` | 68.9 ms ±9%, baseline | 87.8 ms ±15%, baseline |
| 10,000 echoes, streams | `uvloop` | 55 ms ±7%, 1.25× faster | 69.5 ms ±16%, within noise |
| 10,000 echoes, streams and a JSON handler | `asyncio` | 192 ms ±17%, baseline | 234 ms ±15%, baseline |
| 10,000 echoes, streams and a JSON handler | `uvloop` | 178 ms ±16%, within noise | 216 ms ±15%, within noise |

## Finished 2026-12-30 12:25 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| 10,000 tasks that yield once | `asyncio` | 37.4 ms ±5%, baseline |
| 10,000 tasks that yield once | `uvloop` | 29.1 ms ±22%, 1.29× faster |
| 10,000 tasks that sleep up to 9 ms | `asyncio` | 85.3 ms ±11%, baseline |
| 10,000 tasks that sleep up to 9 ms | `uvloop` | 57.9 ms ±16%, 1.47× faster |
| 10,000 echoes, Protocol | `asyncio` | 47.8 ms ±15%, baseline |
| 10,000 echoes, Protocol | `uvloop` | 36.5 ms ±13%, within noise |
| 10,000 echoes, streams | `asyncio` | 81.9 ms ±9%, baseline |
| 10,000 echoes, streams | `uvloop` | 71.1 ms ±13%, within noise |
| 10,000 echoes, streams and a JSON handler | `asyncio` | 227 ms ±10%, baseline |
| 10,000 echoes, streams and a JSON handler | `uvloop` | 203 ms ±11%, within noise |

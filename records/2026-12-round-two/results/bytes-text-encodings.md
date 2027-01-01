# bytes/text-encodings

## Finished 2026-12-30 12:34 UTC. This is the table in the note

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `base64.b64encode` | 66.6 µs ±20%, baseline | 25.3 µs ±25%, 2.63× faster | 25.4 µs ±21%, 2.62× faster |
| `base64.b64decode` | 60.3 µs ±14%, baseline | 31.1 µs ±3%, 1.94× faster | 31.3 µs ±2%, 1.92× faster |
| `pybase64.b64encode` | 2.26 µs ±9%, baseline | 2.02 µs ±7%, within noise | 2.36 µs ±4%, within noise |
| `pybase64.b64decode` | 2.38 µs ±14%, baseline | 2.23 µs ±2%, within noise | 2.4 µs ±5%, within noise |
| `base64.b64encode, 32 bytes` | 121 ns ±28%, baseline | 119 ns ±3%, within noise | 124 ns ±4%, within noise |
| `pybase64.b64encode, 32 bytes` | 38.8 ns ±24%, baseline | 37.5 ns ±3%, within noise | 43.8 ns ±9%, within noise |
| `base64.b32encode` | 3.71 ms ±20%, baseline | 29.4 µs ±24%, 126.10× faster | 32.3 µs ±31%, 114.72× faster |
| `base64.b32decode` | 5.67 ms ±27%, baseline | 38.6 µs ±22%, 146.87× faster | 38.2 µs ±8%, 148.55× faster |
| `base64.b85encode` | 3.8 ms ±33%, baseline | 64.9 µs ±2%, 58.54× faster | 64.8 µs ±1%, 58.68× faster |
| `base64.b85decode` | 4.92 ms ±27%, baseline | 98 µs ±3%, 50.17× faster | 97.7 µs ±3%, 50.34× faster |
| `bytes.hex` | 33.7 µs ±19%, baseline | 5.2 µs ±3%, 6.49× faster | 5.72 µs ±17%, 5.90× faster |
| `bytes.fromhex` | 57 µs ±21%, baseline | 53 µs ±10%, within noise | 52.3 µs ±4%, within noise |

## Finished 2026-12-30 12:38 UTC

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `base64.b64encode` | 63.9 µs ±16%, baseline | 24.4 µs ±10%, 2.62× faster | 31.2 µs ±28%, 2.05× faster |
| `base64.b64decode` | 64.6 µs ±23%, baseline | 32.1 µs ±12%, 2.01× faster | 50.7 µs ±24%, within noise |
| `pybase64.b64encode` | 2.34 µs ±12%, baseline | 2.08 µs ±7%, within noise | 2.41 µs ±4%, within noise |
| `pybase64.b64decode` | 2.49 µs ±19%, baseline | 2.41 µs ±18%, within noise | 2.54 µs ±14%, within noise |
| `base64.b64encode, 32 bytes` | 108 ns ±5%, baseline | 118 ns ±2%, 1.10× slower | 147 ns ±23%, within noise |
| `pybase64.b64encode, 32 bytes` | 36.2 ns ±2%, baseline | 42.1 ns ±28%, within noise | 59.7 ns ±24%, 1.65× slower |
| `base64.b32encode` | 3.45 ms ±2%, baseline | 28.2 µs ±4%, 122.57× faster | 32.3 µs ±18%, 106.81× faster |
| `base64.b32decode` | 5.42 ms ±24%, baseline | 39.9 µs ±24%, 135.71× faster | 43.9 µs ±25%, 123.51× faster |
| `base64.b85encode` | 2.81 ms ±1%, baseline | 65.4 µs ±3%, 42.96× faster | 66.7 µs ±3%, 42.11× faster |
| `base64.b85decode` | 3.95 ms ±2%, baseline | 109 µs ±22%, 36.24× faster | 129 µs ±20%, 30.56× faster |
| `bytes.hex` | 31.5 µs ±4%, baseline | 5.61 µs ±17%, 5.62× faster | 7.39 µs ±26%, 4.27× faster |
| `bytes.fromhex` | 54.6 µs ±13%, baseline | 55.2 µs ±19%, within noise | 77.2 µs ±26%, within noise |

# io/json-encoders

## Finished 2026-12-30 07:52 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| parse 2,000 records | `json.loads` | 1.64 ms ±19%, baseline | 1.44 ms ±1%, baseline |
| parse 2,000 records | `orjson.loads` | 760 µs ±4%, 2.15× faster | not available |
| parse 2,000 records | `msgspec Decoder` | 730 µs ±10%, 2.24× faster | 911 µs ±13%, 1.58× faster |
| parse 2,000 records | `msgspec Decoder(Struct), checks types` | 633 µs ±2%, 2.58× faster | 452 µs ±1%, 3.20× faster |
| parse one record | `json.loads` | 1.59 µs ±12%, baseline | 1.57 µs ±2%, baseline |
| parse one record | `orjson.loads` | 432 ns ±17%, 3.68× faster | not available |
| parse one record | `msgspec Decoder` | 345 ns ±15%, 4.62× faster | 471 ns ±1%, 3.34× faster |
| parse one record | `msgspec Decoder(Struct), checks types` | 328 ns ±16%, 4.84× faster | 340 ns ±2%, 4.64× faster |
| write 2,000 records | `json.dumps, then encode` | 1.12 ms ±2%, baseline | 1.26 ms ±1%, baseline |
| write 2,000 records | `one JSONEncoder, then encode` | 1.16 ms ±1%, 1.04× slower | 1.33 ms ±5%, within noise |
| write 2,000 records | `orjson.dumps` | 183 µs ±2%, 6.13× faster | not available |
| write 2,000 records | `msgspec Encoder` | 276 µs ±1%, 4.07× faster | 355 µs ±6%, 3.55× faster |
| write 2,000 records | `msgspec Encoder, from Struct` | 241 µs ±1%, 4.67× faster | 275 µs ±1%, 4.59× faster |
| write one record | `json.dumps, then encode` | 1.47 µs ±3%, baseline | 1.59 µs ±5%, baseline |
| write one record | `one JSONEncoder, then encode` | 1.31 µs ±2%, 1.12× faster | 1.39 µs ±1%, 1.15× faster |
| write one record | `orjson.dumps` | 151 ns ±2%, 9.73× faster | not available |
| write one record | `msgspec Encoder` | 219 ns ±13%, 6.69× faster | 249 ns ±1%, 6.39× faster |
| write one record | `msgspec Encoder, from Struct` | 191 ns ±1%, 7.68× faster | 212 ns ±6%, 7.53× faster |

## Finished 2026-12-30 08:21 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| parse 2,000 records | `json.loads` | 1.66 ms ±24%, baseline | 1.7 ms ±21%, baseline |
| parse 2,000 records | `orjson.loads` | 782 µs ±12%, 2.12× faster | not available |
| parse 2,000 records | `msgspec Decoder` | 767 µs ±18%, 2.16× faster | 1.01 ms ±23%, 1.69× faster |
| parse 2,000 records | `msgspec Decoder(Struct), checks types` | 678 µs ±19%, 2.44× faster | 455 µs ±2%, 3.74× faster |
| parse one record | `json.loads` | 1.57 µs ±2%, baseline | 1.61 µs ±4%, baseline |
| parse one record | `orjson.loads` | 431 ns ±16%, 3.64× faster | not available |
| parse one record | `msgspec Decoder` | 335 ns ±4%, 4.68× faster | 487 ns ±14%, 3.31× faster |
| parse one record | `msgspec Decoder(Struct), checks types` | 321 ns ±5%, 4.88× faster | 341 ns ±2%, 4.72× faster |
| write 2,000 records | `json.dumps, then encode` | 1.12 ms ±3%, baseline | 1.34 ms ±17%, baseline |
| write 2,000 records | `one JSONEncoder, then encode` | 1.27 ms ±18%, within noise | 1.39 ms ±12%, within noise |
| write 2,000 records | `orjson.dumps` | 189 µs ±10%, 5.96× faster | not available |
| write 2,000 records | `msgspec Encoder` | 308 µs ±25%, 3.65× faster | 357 µs ±4%, 3.76× faster |
| write 2,000 records | `msgspec Encoder, from Struct` | 253 µs ±15%, 4.44× faster | 280 µs ±7%, 4.81× faster |
| write one record | `json.dumps, then encode` | 1.53 µs ±13%, baseline | 1.66 µs ±15%, baseline |
| write one record | `one JSONEncoder, then encode` | 1.38 µs ±15%, within noise | 1.49 µs ±16%, within noise |
| write one record | `orjson.dumps` | 158 ns ±18%, 9.65× faster | not available |
| write one record | `msgspec Encoder` | 224 ns ±17%, 6.83× faster | 271 ns ±24%, 6.13× faster |
| write one record | `msgspec Encoder, from Struct` | 192 ns ±2%, 7.95× faster | 230 ns ±20%, 7.22× faster |

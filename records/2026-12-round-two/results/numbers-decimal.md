# numbers/decimal

## Finished 2026-12-30 10:08 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| multiply and add | `Decimal` | 192 µs ±24%, baseline | 150 µs ±29%, baseline | 177 µs ±18%, baseline |
| multiply and add | `integer cents` | 36.1 µs ±26%, 5.33× faster | 22.9 µs ±9%, 6.55× faster | 36.2 µs ±18%, 4.90× faster |
| multiply and add | `float, rounded at the end` | 38.5 µs ±20%, 5.00× faster | 22.4 µs ±8%, 6.71× faster | 38.4 µs ±20%, 4.62× faster |
| read a price | `Decimal(text)` | 92.6 µs ±24%, baseline | 77.2 µs ±2%, baseline | 111 µs ±31%, baseline |
| read a price | `text to integer cents` | 163 µs ±23%, 1.76× slower | 120 µs ±5%, 1.56× slower | 162 µs ±18%, within noise |
| read a price | `float(text)` | 51.5 µs ±28%, 1.80× faster | 38.7 µs ±1%, 1.99× faster | 56.2 µs ±26%, 1.97× faster |
| write a price | `f"{price:,.2f}", Decimal` | 181 µs ±26%, baseline | 139 µs ±19%, baseline | 192 µs ±24%, baseline |
| write a price | `integer cents` | 382 µs ±22%, 2.11× slower | 359 µs ±29%, 2.58× slower | 478 µs ±24%, 2.49× slower |
| write a price | `f"{price:,.2f}", float` | 244 µs ±24%, within noise | 198 µs ±9%, 1.42× slower | 268 µs ±22%, within noise |
| prices in JSON | `json.loads(text, parse_float=Decimal)` | 216 µs ±16%, baseline | 206 µs ±8%, baseline | 330 µs ±23%, baseline |
| prices in JSON | `json.loads(text), then round to cents` | 195 µs ±10%, within noise | 200 µs ±18%, within noise | 270 µs ±26%, within noise |
| prices in JSON | `json.loads(text), floats` | 142 µs ±21%, 1.52× faster | 145 µs ±20%, 1.42× faster | 186 µs ±22%, 1.77× faster |

## Finished 2026-12-30 12:09 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read, multiply, add, write the total | `Decimal` | 231 µs ±7%, baseline | 317 µs ±17%, baseline | 278 µs ±5%, baseline |
| read, multiply, add, write the total | `integer cents` | 105 µs ±21%, 2.20× faster | 89.2 µs ±17%, 3.56× faster | 121 µs ±23%, 2.30× faster |
| multiply and add | `Decimal` | 140 µs ±14%, baseline | 132 µs ±12%, baseline | 183 µs ±22%, baseline |
| multiply and add | `integer cents` | 29.6 µs ±18%, 4.74× faster | 26.4 µs ±15%, 4.98× faster | 33.7 µs ±2%, 5.42× faster |
| multiply and add | `float, rounded at the end` | 29.2 µs ±4%, 4.81× faster | 29.7 µs ±20%, 4.43× faster | 40 µs ±23%, 4.57× faster |
| read a price | `Decimal(text)` | 78.7 µs ±4%, baseline | 102 µs ±24%, baseline | 105 µs ±26%, baseline |
| read a price | `text to integer cents` | 166 µs ±29%, 2.10× slower | 149 µs ±22%, within noise | 158 µs ±22%, within noise |
| read a price | `round(float(text) * 100)` | 86 µs ±24%, within noise | 95.5 µs ±21%, within noise | 91.5 µs ±27%, within noise |
| read a price | `float(text)` | 51.7 µs ±29%, 1.52× faster | 41.4 µs ±9%, 2.45× faster | 50.8 µs ±18%, 2.06× faster |
| write a price | `f"{price:,.2f}", Decimal` | 163 µs ±22%, baseline | 156 µs ±25%, baseline | 161 µs ±20%, baseline |
| write a price | `integer cents` | 331 µs ±15%, 2.04× slower | 301 µs ±10%, 1.93× slower | 381 µs ±21%, 2.37× slower |
| write a price | `f"{price:,.2f}", float` | 213 µs ±18%, within noise | 213 µs ±16%, within noise | 218 µs ±14%, within noise |
| prices in JSON | `json.loads(text, parse_float=Decimal)` | 212 µs ±9%, baseline | 263 µs ±24%, baseline | 256 µs ±18%, baseline |
| prices in JSON | `json.loads(text), then round to cents` | 238 µs ±25%, within noise | 191 µs ±8%, within noise | 255 µs ±26%, within noise |
| prices in JSON | `json.loads(text), floats` | 167 µs ±24%, within noise | 132 µs ±5%, 1.99× faster | 158 µs ±9%, 1.62× faster |

## Finished 2026-12-30 12:30 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| read, multiply, add, write the total | `Decimal` | 228 µs ±3%, baseline |
| read, multiply, add, write the total | `integer cents` | 95.4 µs ±1%, 2.39× faster |
| multiply and add | `Decimal` | 132 µs ±2%, baseline |
| multiply and add | `integer cents` | 28.1 µs ±1%, 4.69× faster |
| multiply and add | `float, rounded at the end` | 29.2 µs ±4%, 4.52× faster |
| read a price | `Decimal(text)` | 77.3 µs ±1%, baseline |
| read a price | `text to integer cents` | 140 µs ±8%, 1.81× slower |
| read a price | `round(float(text) * 100)` | 76.8 µs ±4%, within noise |
| read a price | `float(text)` | 43.4 µs ±7%, 1.78× faster |
| write a price | `f"{price:,.2f}", Decimal` | 138 µs ±6%, baseline |
| write a price | `integer cents` | 310 µs ±1%, 2.25× slower |
| write a price | `f"{price:,.2f}", float` | 194 µs ±2%, 1.40× slower |
| prices in JSON | `json.loads(text, parse_float=Decimal)` | 201 µs ±2%, baseline |
| prices in JSON | `json.loads(text), then round to cents` | 187 µs ±7%, within noise |
| prices in JSON | `json.loads(text), floats` | 138 µs ±17%, 1.45× faster |

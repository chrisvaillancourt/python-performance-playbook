# collections/key-types

## Finished 2026-12-30 10:00 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| make a key, look it up | `(country, sku), a tuple` | 46.6 µs ±5%, baseline | 44.7 µs ±13%, baseline | 50.5 µs ±2%, baseline |
| make a key, look it up | `NamedTuple` | 148 µs ±3%, 3.17× slower | 152 µs ±8%, 3.40× slower | 173 µs ±26%, 3.43× slower |
| make a key, look it up | `@dataclass(frozen=True)` | 301 µs ±1%, 6.46× slower | 299 µs ±8%, 6.68× slower | 442 µs ±27%, 8.74× slower |
| make a key, look it up | `PRICES[country][sku], nested dicts` | 36.6 µs ±5%, 1.27× faster | 31 µs ±4%, 1.44× faster | 46.8 µs ±14%, within noise |
| look up with a key that exists | `tuple` | 31.2 µs ±4%, baseline | 35.3 µs ±20%, baseline | 36 µs ±19%, baseline |
| look up with a key that exists | `NamedTuple` | 31.4 µs ±7%, within noise | 34.1 µs ±7%, within noise | 35.1 µs ±10%, within noise |
| look up with a key that exists | `@dataclass(frozen=True)` | 151 µs ±17%, 4.82× slower | 176 µs ±30%, 4.97× slower | 171 µs ±26%, 4.76× slower |

## Finished 2026-12-30 12:04 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| make a key, look it up | `(country, sku), a tuple` | 74 µs ±21%, baseline | 75.8 µs ±19%, baseline | 76 µs ±20%, baseline |
| make a key, look it up | `NamedTuple` | 184 µs ±12%, 2.49× slower | 207 µs ±15%, 2.73× slower | 190 µs ±16%, 2.50× slower |
| make a key, look it up | `@dataclass(frozen=True)` | 353 µs ±18%, 4.77× slower | 346 µs ±24%, 4.57× slower | 401 µs ±27%, 5.28× slower |
| make a key, look it up | `PRICES[country][sku], nested dicts` | 50.8 µs ±14%, 1.46× faster | 42.9 µs ±10%, 1.77× faster | 54 µs ±6%, 1.41× faster |
| look up with a key that exists | `tuple` | 60.5 µs ±21%, baseline | 53.4 µs ±15%, baseline | 54.3 µs ±9%, baseline |
| look up with a key that exists | `NamedTuple` | 64.9 µs ±25%, within noise | 57 µs ±25%, within noise | 54.4 µs ±11%, within noise |
| look up with a key that exists | `@dataclass(frozen=True)` | 167 µs ±22%, 2.76× slower | 165 µs ±27%, 3.10× slower | 190 µs ±28%, 3.49× slower |

## Finished 2026-12-30 12:28 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| make a key, look it up | `(country, sku), a tuple` | 69.1 µs ±21%, baseline |
| make a key, look it up | `NamedTuple` | 182 µs ±12%, 2.64× slower |
| make a key, look it up | `@dataclass(frozen=True)` | 324 µs ±15%, 4.70× slower |
| make a key, look it up | `PRICES[country][sku], nested dicts` | 45.3 µs ±5%, 1.52× faster |
| look up with a key that exists | `tuple` | 50.2 µs ±2%, baseline |
| look up with a key that exists | `NamedTuple` | 50.3 µs ±2%, within noise |
| look up with a key that exists | `@dataclass(frozen=True)` | 148 µs ±4%, 2.96× slower |

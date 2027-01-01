# functions/type-checks

## Finished 2026-12-30 09:52 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| protocol with attributes, all match | `isinstance(item, Priced)` | 3.66 ms ±32%, baseline | 3.38 ms ±20%, baseline | 3.44 ms ±6%, baseline |
| protocol with attributes, all match | `isinstance(item, Product), the class` | 33.8 µs ±20%, 108.17× faster | 24.3 µs ±13%, 139.20× faster | 32.8 µs ±3%, 104.90× faster |
| protocol with attributes, all match | `hasattr for each member` | 109 µs ±29%, 33.68× faster | 65.5 µs ±3%, 51.60× faster | 93.1 µs ±4%, 36.92× faster |
| protocol with attributes, none match | `isinstance(item, Priced)` | 2.09 ms ±27%, baseline | 1.38 ms ±2%, baseline | 1.76 ms ±6%, baseline |
| protocol with attributes, none match | `isinstance(item, Product), the class` | 44.8 µs ±25%, 46.76× faster | 34.4 µs ±24%, 40.25× faster | 45.3 µs ±17%, 38.94× faster |
| protocol with attributes, none match | `hasattr for each member` | 54.9 µs ±23%, 38.16× faster | 30.1 µs ±6%, 45.97× faster | 46.2 µs ±22%, 38.18× faster |
| protocol with only methods, all match | `isinstance(item, HasTotal)` | 226 µs ±25%, baseline | 168 µs ±2%, baseline | 273 µs ±14%, baseline |
| protocol with only methods, all match | `isinstance(item, Product), the class` | 38.7 µs ±21%, 5.86× faster | 23.4 µs ±6%, 7.18× faster | 36.9 µs ±26%, 7.39× faster |
| protocol with only methods, all match | `hasattr(item, "total")` | 49.1 µs ±21%, 4.61× faster | 41.8 µs ±8%, 4.01× faster | 52.5 µs ±13%, 5.19× faster |
| three types, one function each | `singledispatch` | 204 µs ±17%, baseline | 212 µs ±18%, baseline | 264 µs ±12%, baseline |
| three types, one function each | `if isinstance(...)` | 54.6 µs ±16%, 3.74× faster | 37.7 µs ±2%, 5.64× faster | 55.8 µs ±1%, 4.73× faster |
| three types, one function each | `match item: case Product()` | 56.6 µs ±14%, 3.61× faster | 40.3 µs ±8%, 5.26× faster | 62.9 µs ±10%, 4.20× faster |
| three types, one function each | `dict of functions by type(item)` | 53.4 µs ±15%, 3.82× faster | 39.3 µs ±5%, 5.40× faster | 55.2 µs ±1%, 4.79× faster |
| three types, one function each | `item.cost(), a method of each class` | 30.2 µs ±1%, 6.77× faster | 24.7 µs ±1%, 8.61× faster | 35.2 µs ±4%, 7.51× faster |

## Finished 2026-12-30 11:43 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| protocol with attributes, all match | `isinstance(item, Priced)` | 2.97 ms ±6%, baseline | 3.06 ms ±18%, baseline | 3.85 ms ±20%, baseline |
| protocol with attributes, all match | `isinstance(item, Product), the class` | 30.8 µs ±3%, 96.59× faster | 24.1 µs ±8%, 126.68× faster | 33.8 µs ±14%, 113.75× faster |
| protocol with attributes, all match | `hasattr for each member` | 83.4 µs ±6%, 35.61× faster | 66.1 µs ±3%, 46.22× faster | 98.8 µs ±20%, 38.98× faster |
| protocol with attributes, none match | `isinstance(item, Priced)` | 1.51 ms ±16%, baseline | 1.9 ms ±41%, baseline | 1.86 ms ±19%, baseline |
| protocol with attributes, none match | `isinstance(item, Product), the class` | 36.2 µs ±2%, 41.67× faster | 40.3 µs ±27%, 47.14× faster | 50.1 µs ±26%, 37.11× faster |
| protocol with attributes, none match | `hasattr for each member` | 39.9 µs ±11%, 37.83× faster | 31 µs ±6%, 61.30× faster | 52.8 µs ±22%, 35.24× faster |
| protocol with attributes, class with slots | `isinstance(item, Priced)` | 186 µs ±3%, baseline | 182 µs ±18%, baseline | 332 µs ±23%, baseline |
| protocol with attributes, class with slots | `isinstance(item, SlotProduct), the class` | 30.6 µs ±2%, 6.06× faster | 26.9 µs ±23%, 6.78× faster | 39.3 µs ±21%, 8.45× faster |
| protocol with only methods, all match | `isinstance(item, HasTotal)` | 214 µs ±35%, baseline | 207 µs ±24%, baseline | 326 µs ±28%, baseline |
| protocol with only methods, all match | `isinstance(item, Product), the class` | 31.4 µs ±6%, 6.82× faster | 27.4 µs ±24%, 7.57× faster | 43.2 µs ±28%, 7.55× faster |
| protocol with only methods, all match | `hasattr(item, "total")` | 45.9 µs ±5%, 4.67× faster | 45.3 µs ±18%, 4.58× faster | 62.9 µs ±25%, 5.18× faster |
| three types, one function each | `singledispatch` | 233 µs ±24%, baseline | 218 µs ±14%, baseline | 352 µs ±21%, baseline |
| three types, one function each | `if isinstance(...)` | 63.5 µs ±30%, 3.67× faster | 42.6 µs ±21%, 5.13× faster | 83.5 µs ±22%, 4.21× faster |
| three types, one function each | `match item: case Product()` | 59.7 µs ±22%, 3.90× faster | 40.9 µs ±5%, 5.34× faster | 77 µs ±25%, 4.57× faster |
| three types, one function each | `dict of functions by type(item)` | 62.5 µs ±24%, 3.73× faster | 39.4 µs ±8%, 5.53× faster | 63.2 µs ±23%, 5.57× faster |
| three types, one function each | `item.cost(), a method of each class` | 33.7 µs ±21%, 6.91× faster | 26.4 µs ±7%, 8.26× faster | 41.7 µs ±23%, 8.42× faster |

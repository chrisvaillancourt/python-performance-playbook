# objects/to-dict

## Finished 2026-12-30 10:03 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| flat records | `dataclasses.asdict(item)` | 807 µs ±18%, baseline | 662 µs ±8%, baseline | 773 µs ±3%, baseline |
| flat records | `a dict display` | 84.5 µs ±19%, 9.55× faster | 80.2 µs ±23%, 8.26× faster | 90.2 µs ±10%, 8.57× faster |
| flat records | `vars(item).copy()` | 91.8 µs ±23%, 8.78× faster | 90.3 µs ±27%, 7.33× faster | 95.5 µs ±8%, 8.09× faster |
| flat records | `getattr for each field name` | 134 µs ±7%, 6.02× faster | 121 µs ±18%, 5.47× faster | 187 µs ±24%, 4.14× faster |
| records with a list of others | `dataclasses.asdict(order)` | 3.81 ms ±23%, baseline | 2.96 ms ±7%, baseline | 3.54 ms ±20%, baseline |
| records with a list of others | `a function for each class` | 589 µs ±19%, 6.46× faster | 498 µs ±4%, 5.95× faster | 530 µs ±26%, 6.68× faster |

## Finished 2026-12-30 12:25 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| flat records | `dataclasses.asdict(item)` | 832 µs ±18%, baseline |
| flat records | `a dict display` | 90.3 µs ±17%, 9.21× faster |
| flat records | `vars(item).copy()` | 89.5 µs ±6%, 9.29× faster |
| flat records | `getattr for each field name` | 158 µs ±26%, 5.27× faster |
| records with a list of others | `dataclasses.asdict(order)` | 3.28 ms ±8%, baseline |
| records with a list of others | `a function for each class` | 626 µs ±20%, 5.24× faster |

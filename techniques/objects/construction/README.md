# Choose the cheapest record type that fits

For many small records, a slotted dataclass is the best general choice without a package. 1,000 of them with two fields used @@memory: two fields, @dataclass(slots=True)@@ instead of the @@memory: two fields, class@@ of an ordinary class, and creating them was @@ratio: two fields, @dataclass(slots=True)@@ faster.

A frozen dataclass is expensive to create, because its `__init__` has to go around its own protection against assignment. It took @@ratio: 1,000 records, @dataclass(slots=True, frozen=True)@@ as long as a class for 1,000 records, and @@ratio: 300,000 records, frozen@@ for 300,000, where garbage collection takes most of the time. For many immutable records, write `class Point(msgspec.Struct, frozen=True)` with the package `msgspec`: @@ratio: 1,000 records, msgspec.Struct against the class@@ faster than a class, and @@ratio: 300,000 records, msgspec.Struct against the class@@ for 300,000.

```python
@dataclass(slots=True)
class Point:
    x: int
    y: int
```

A plain tuple was @@ratio: two fields, tuple@@ faster than a class, when you can live without field names. `NamedTuple` gives the names back, but took @@ratio: two fields, NamedTuple@@ as long as a class.

Slots save about 40 to 50 bytes for each record, so the share gets smaller with more fields: @@memory: ten fields, @dataclass(slots=True)@@ instead of @@memory: ten fields, @dataclass@@ with ten.

## Use it when

- The program creates or keeps hundreds of thousands of records, and their fields are known. Also [pause garbage collection](../../interpreter/pause-gc/README.md) while you create them.

## Don't use it when

- Code adds attributes to instances later, or uses `cached_property`. Both fail with `slots=True`.
- You need the records as dict keys or in a set. A dataclass without `frozen=True` can't be hashed, and for a few records freezing costs nothing that matters.
- The records are millions of plain numbers. Use [an array](../../collections/compact-numbers/README.md) or [NumPy](../../numbers/numpy/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 3 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records, two fields | `class` | 64.7 µs ±34%, baseline | 57 µs ±1%, baseline | 80.8 µs ±23%, baseline |
| 1,000 records, two fields | `@dataclass` | 57.7 µs ±1%, within noise | 58 µs ±8%, within noise | 74.8 µs ±1%, within noise |
| 1,000 records, two fields | `@dataclass(slots=True)` | 52.4 µs ±3%, within noise | 51 µs ±1%, 1.12× faster | 69.8 µs ±1%, within noise |
| 1,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 132 µs ±1%, 2.05× slower | 130 µs ±1%, 2.27× slower | 145 µs ±1%, 1.80× slower |
| 1,000 records, two fields | `msgspec.Struct, frozen=True` | 40 µs ±2%, 1.62× faster | 39 µs ±1%, 1.46× faster | 42.3 µs ±1%, 1.91× faster |
| 1,000 records, two fields | `NamedTuple` | 104 µs ±1%, 1.61× slower | 108 µs ±2%, 1.89× slower | 103 µs ±1%, 1.27× slower |
| 1,000 records, two fields | `dict` | 49.5 µs ±14%, within noise | 44.7 µs ±1%, 1.27× faster | 54 µs ±1%, 1.50× faster |
| 1,000 records, two fields | `tuple` | 14.3 µs ±0%, 4.53× faster | 13.5 µs ±4%, 4.21× faster | 16.4 µs ±1%, 4.92× faster |
| 1,000 records, ten fields | `@dataclass` | 96.4 µs ±0%, baseline | 85.4 µs ±1%, baseline | 200 µs ±1%, baseline |
| 1,000 records, ten fields | `@dataclass(slots=True)` | 89.6 µs ±6%, 1.08× faster | 73.4 µs ±1%, 1.16× faster | 197 µs ±2%, within noise |
| 300,000 records, two fields | `class` | 54.6 ms ±3%, baseline | 55.7 ms ±5%, baseline | 66 ms ±7%, baseline |
| 300,000 records, two fields | `@dataclass(slots=True)` | 45.9 ms ±7%, 1.19× faster | 47.4 ms ±10%, 1.17× faster | 57.9 ms ±5%, 1.14× faster |
| 300,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 73.5 ms ±2%, 1.34× slower | 73.1 ms ±7%, 1.31× slower | 84.2 ms ±2%, 1.28× slower |
| 300,000 records, two fields | `msgspec.Struct, frozen=True` | 18.1 ms ±2%, 3.02× faster | 18 ms ±2%, 3.10× faster | 35.9 ms ±3%, 1.84× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records, two fields | `class` | 94.7 KiB | 94.7 KiB | 100 KiB |
| 1,000 records, two fields | `@dataclass` | 94.7 KiB | 94.7 KiB | 100 KiB |
| 1,000 records, two fields | `@dataclass(slots=True)` | 55.6 KiB | 55.6 KiB | 62 KiB |
| 1,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 55.7 KiB | 55.7 KiB | 62.1 KiB |
| 1,000 records, two fields | `msgspec.Struct, frozen=True` | 55.6 KiB | 55.6 KiB | 62 KiB |
| 1,000 records, two fields | `NamedTuple` | 79.2 KiB | 79.2 KiB | 85 KiB |
| 1,000 records, two fields | `dict` | 188 KiB | 188 KiB | 191 KiB |
| 1,000 records, two fields | `tuple` | 71.2 KiB | 71.2 KiB | 77.2 KiB |
| 1,000 records, ten fields | `@dataclass` | 165 KiB | 165 KiB | 168 KiB |
| 1,000 records, ten fields | `@dataclass(slots=True)` | 118 KiB | 118 KiB | 123 KiB |
| 300,000 records, two fields | `class` | 36.8 MiB | 36.8 MiB | 42.1 MiB |
| 300,000 records, two fields | `@dataclass(slots=True)` | 25.3 MiB | 25.3 MiB | 31.1 MiB |
| 300,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 25.3 MiB | 25.3 MiB | 31.1 MiB |
| 300,000 records, two fields | `msgspec.Struct, frozen=True` | 25.3 MiB | 25.3 MiB | 31.1 MiB |

Each run creates the records and keeps them until the end. The memory includes the list and the integers above 1,024.

## Sources

- [`dataclasses`, `slots` and `frozen`](https://docs.python.org/3.15/library/dataclasses.html#dataclasses.dataclass)
- [`__slots__`](https://docs.python.org/3.15/reference/datamodel.html#slots), and [how objects store their attributes](https://github.com/python/cpython/blob/3.15/Objects/object_layout.md)
- [msgspec: structs and garbage collection](https://jcristharif.com/msgspec/structs.html#disabling-garbage-collection)

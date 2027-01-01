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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 32 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records, two fields | `class` | 61.1 µs ±15%, baseline | 87 µs ±24%, baseline | 85.3 µs ±24%, baseline |
| 1,000 records, two fields | `@dataclass` | 60.3 µs ±8%, within noise | 73.7 µs ±26%, within noise | 76.4 µs ±2%, within noise |
| 1,000 records, two fields | `@dataclass(slots=True)` | 56.9 µs ±22%, within noise | 66.1 µs ±24%, within noise | 75.2 µs ±17%, within noise |
| 1,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 134 µs ±2%, 2.19× slower | 162 µs ±27%, 1.86× slower | 156 µs ±18%, 1.83× slower |
| 1,000 records, two fields | `msgspec.Struct, frozen=True` | 42.7 µs ±14%, 1.43× faster | 50.5 µs ±28%, 1.72× faster | 50.7 µs ±27%, 1.68× faster |
| 1,000 records, two fields | `NamedTuple` | 105 µs ±3%, 1.72× slower | 123 µs ±25%, within noise | 108 µs ±5%, within noise |
| 1,000 records, two fields | `dict` | 50.2 µs ±4%, within noise | 48.1 µs ±16%, 1.81× faster | 55 µs ±1%, 1.55× faster |
| 1,000 records, two fields | `tuple` | 19 µs ±26%, 3.22× faster | 14.7 µs ±21%, 5.93× faster | 18 µs ±19%, 4.73× faster |
| 1,000 records, ten fields | `@dataclass` | 126 µs ±30%, baseline | 89.1 µs ±12%, baseline | 205 µs ±1%, baseline |
| 1,000 records, ten fields | `@dataclass(slots=True)` | 97.2 µs ±13%, within noise | 84.7 µs ±26%, within noise | 214 µs ±9%, within noise |
| 300,000 records, two fields | `class` | 72.5 ms ±20%, baseline | 67.7 ms ±18%, baseline | 90.5 ms ±13%, baseline |
| 300,000 records, two fields | `@dataclass(slots=True)` | 67.6 ms ±20%, within noise | 53.2 ms ±12%, within noise | 76 ms ±22%, within noise |
| 300,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 93.5 ms ±24%, within noise | 101 ms ±23%, within noise | 96 ms ±4%, within noise |
| 300,000 records, two fields | `msgspec.Struct, frozen=True` | 26.9 ms ±21%, 2.69× faster | 23.3 ms ±23%, 2.90× faster | 46.8 ms ±12%, 1.94× faster |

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

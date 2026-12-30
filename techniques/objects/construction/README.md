# Choose the cheapest record type that fits

For many small records, a slotted dataclass is the best general choice. 1,000 of them used 55.6 KiB instead of the 94.7 KiB of an ordinary class, and creating them was 1.09× faster. A frozen dataclass is the trap: construction was 2.33× slower, because its `__init__` has to go around its own protection against assignment.

```python
from dataclasses import dataclass


@dataclass(slots=True)
class Point:
    x: int
    y: int
```

A plain tuple was 3.97× faster than a class, when you can live without field names. `NamedTuple` gives the names back, but creating one took 1.83× as long as creating an instance of a class.

## Use it when

- The program creates or keeps hundreds of thousands of records.
- The fields are known in advance. `__slots__` removes the dictionary of each instance, which is where the memory goes.

## Don't use it when

- Code adds attributes to instances later. With `slots=True` that raises `AttributeError`.
- You need immutable, hashable records and create few of them. `frozen=True` is worth its cost there.
- The records are all numbers and there are millions of them. Use [an array](../../collections/compact-numbers/README.md) or [NumPy](../../numbers/numpy/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `class` | 56.3 µs ±2% | baseline |
| default | `@dataclass` | 56.9 µs ±1% | within noise |
| default | `@dataclass(slots=True)` | 51.6 µs ±1% | 1.09× faster |
| default | `@dataclass(slots=True, frozen=True)` | 131 µs ±0% | 2.33× slower |
| default | `NamedTuple` | 103 µs ±1% | 1.83× slower |
| default | `dict` | 48.1 µs ±1% | 1.17× faster |
| default | `tuple` | 14.2 µs ±1% | 3.97× faster |
| default + JIT | `class` | 56.5 µs ±1% | baseline |
| default + JIT | `@dataclass` | 56.2 µs ±1% | within noise |
| default + JIT | `@dataclass(slots=True)` | 50.7 µs ±1% | 1.12× faster |
| default + JIT | `@dataclass(slots=True, frozen=True)` | 129 µs ±1% | 2.28× slower |
| default + JIT | `NamedTuple` | 106 µs ±1% | 1.87× slower |
| default + JIT | `dict` | 44.2 µs ±8% | 1.28× faster |
| default + JIT | `tuple` | 13.4 µs ±1% | 4.23× faster |
| free-threaded | `class` | 74 µs ±4% | baseline |
| free-threaded | `@dataclass` | 73.2 µs ±1% | within noise |
| free-threaded | `@dataclass(slots=True)` | 68 µs ±1% | 1.09× faster |
| free-threaded | `@dataclass(slots=True, frozen=True)` | 142 µs ±2% | 1.92× slower |
| free-threaded | `NamedTuple` | 102 µs ±2% | 1.38× slower |
| free-threaded | `dict` | 53.4 µs ±2% | 1.39× faster |
| free-threaded | `tuple` | 16.3 µs ±1% | 4.53× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Variant | default | default + JIT | free-threaded |
|---|---|---|---|
| `class` | 94.7 KiB | 94.7 KiB | 100 KiB |
| `@dataclass` | 94.7 KiB | 94.7 KiB | 100 KiB |
| `@dataclass(slots=True)` | 55.6 KiB | 55.6 KiB | 62 KiB |
| `@dataclass(slots=True, frozen=True)` | 55.7 KiB | 55.7 KiB | 62.1 KiB |
| `NamedTuple` | 79.2 KiB | 79.2 KiB | 85 KiB |
| `dict` | 188 KiB | 188 KiB | 191 KiB |
| `tuple` | 71.2 KiB | 71.2 KiB | 77.2 KiB |

Each run creates 1,000 records of two integers and keeps them until the end. The memory includes the list that holds them.

## Sources

- [`dataclasses`, `slots` and `frozen`](https://docs.python.org/3.15/library/dataclasses.html#dataclasses.dataclass)
- [`__slots__`](https://docs.python.org/3.15/reference/datamodel.html#slots)

# Store millions of numbers in an `array`

A list of floats holds a pointer to a separate object for each number. `array("d")` packs the values into 8 bytes each: @@memory: build, floats / array("d")@@ instead of @@memory: build, floats / list@@ for 100,000 floats.

Once a list has been sorted or shuffled, its objects lie in [random order in memory](../memory-order/README.md), and the array is faster to read: `sum()` of a million sorted floats was @@ratio: sum() of 1,000,000, sorted before / array("d")@@ faster and a loop @@ratio: loop over 1,000,000, sorted before / array("d")@@. For 100,000 floats in the order they were made, the list won, because Python makes a float object for each value it reads from an array: `sum()` was @@ratio: sum() of 100,000 / array("d")@@ slower and a loop @@ratio: loop over 100,000 / array("d")@@.

```python
from array import array

samples = array("d")  # float64; "q" is int64, "f" is float32
samples.append(1.5)
samples.tofile(file)  # writes the raw bytes
view = memoryview(samples)  # slices without copying
```

Python 3.15 adds the type codes `"e"` (16-bit float), `"Zf"` and `"Zd"` (complex).

## Use it when

- You keep millions of numbers in memory.
- You pass raw numbers to a file, a socket, [shared memory](../../concurrency/large-arguments/README.md) or a C library.

## Don't use it when

- You do arithmetic on the values. [NumPy](../../numbers/numpy/README.md) stores them the same way and computes without making objects.
- There are only thousands of numbers. The list is faster then.
- The numbers are integers up to 1,024. Python has one object for each of those, so a list is as small as `"q"`. Only a smaller type code helps: 100,000 integers below 100 took @@memory: build, integers up to 99 / list@@ in a list and @@memory: build, integers up to 99 / array("h")@@ as `"h"` (16 bits).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| build | `list` | 2.35 ms ±2%, baseline | 2.16 ms ±2%, baseline | 2.56 ms ±1%, baseline |
| build | `array("d")` | 4.38 ms ±1%, 1.87× slower | 4.66 ms ±2%, 2.15× slower | 4.87 ms ±1%, 1.90× slower |
| sum() | `list` | 369 µs ±1%, baseline | 360 µs ±2%, baseline | 427 µs ±1%, baseline |
| sum() | `array("d")` | 444 µs ±1%, 1.20× slower | 443 µs ±1%, 1.23× slower | 754 µs ±14%, 1.77× slower |
| loop | `list` | 1.8 ms ±1%, baseline | 1.14 ms ±2%, baseline | 2.36 ms ±1%, baseline |
| loop | `array("d")` | 2.21 ms ±1%, 1.23× slower | 1.59 ms ±1%, 1.40× slower | 2.66 ms ±2%, 1.13× slower |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| build | `list` | 3.05 MiB | 3.05 MiB | 4.84 MiB |
| build | `array("d")` | 798 KiB | 798 KiB | 798 KiB |
| sum() | `list` | 72 B | 72 B | 88 B |
| sum() | `array("d")` | 104 B | 104 B | 136 B |
| loop | `list` | 72 B | 48 B | 120 B |
| loop | `array("d")` | 152 B | 128 B | 216 B |

## Sources

- [`array`](https://docs.python.org/3.15/library/array.html)

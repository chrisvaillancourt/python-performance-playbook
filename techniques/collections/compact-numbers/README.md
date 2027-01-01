# Store millions of numbers in an `array`

A list of floats holds a pointer to a separate object for each number. `array("d")` packs the values into 8 bytes each: 798 KiB instead of 3.05 MiB for 100,000 floats. Building it took 1.86× as long.

Once a list has been sorted or shuffled, its objects lie in [random order in memory](../memory-order/README.md), and the array is faster to read: `sum()` of a million sorted floats was 2.33× faster and a loop 1.13×. (On the free-threaded build, only `sum()` was.) For floats in the order they were made, the list was as fast or faster, because Python makes a float object for each value it reads from an array. With 100,000 of them, `sum()` was 1.19× slower over the array and a loop 1.24×.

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
- The numbers are integers up to 1,024. Python has one object for each of those, so a list is as small as `"q"`. Only a smaller type code helps: 100,000 integers below 100 took 782 KiB in a list and 200 KiB as `"h"` (16 bits).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 3 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| build, floats | `list` | 2.28 ms ±3%, baseline | 2.16 ms ±2%, baseline | 2.54 ms ±1%, baseline |
| build, floats | `array("d")` | 4.26 ms ±2%, 1.86× slower | 4.72 ms ±1%, 2.18× slower | 4.85 ms ±1%, 1.91× slower |
| build, integers up to 99 | `list` | 1.7 ms ±1%, baseline | 1.51 ms ±2%, baseline | 2.16 ms ±1%, baseline |
| build, integers up to 99 | `array("q")` | 4.61 ms ±23%, 2.72× slower | 4.7 ms ±10%, 3.11× slower | 4.91 ms ±0%, 2.28× slower |
| build, integers up to 99 | `array("h")` | 4.21 ms ±2%, 2.48× slower | 4.58 ms ±0%, 3.03× slower | 4.61 ms ±0%, 2.13× slower |
| sum() of 100,000 | `list` | 373 µs ±1%, baseline | 371 µs ±1%, baseline | 430 µs ±1%, baseline |
| sum() of 100,000 | `array("d")` | 445 µs ±0%, 1.19× slower | 435 µs ±2%, 1.17× slower | 742 µs ±1%, 1.73× slower |
| loop over 100,000 | `list` | 1.83 ms ±1%, baseline | 1.15 ms ±4%, baseline | 2.42 ms ±4%, baseline |
| loop over 100,000 | `array("d")` | 2.26 ms ±2%, 1.24× slower | 1.63 ms ±1%, 1.42× slower | 2.71 ms ±1%, 1.12× slower |
| sum() of 1,000,000 | `list` | 3.84 ms ±16%, baseline | 3.69 ms ±2%, baseline | 4.64 ms ±2%, baseline |
| sum() of 1,000,000 | `array("d")` | 4.28 ms ±1%, within noise | 4.27 ms ±2%, 1.16× slower | 7.7 ms ±4%, 1.66× slower |
| sum() of 1,000,000, sorted before | `list` | 9.87 ms ±5%, baseline | 10.2 ms ±5%, baseline | 13.3 ms ±10%, baseline |
| sum() of 1,000,000, sorted before | `array("d")` | 4.24 ms ±1%, 2.33× faster | 4.27 ms ±2%, 2.39× faster | 7.67 ms ±3%, 1.73× faster |
| loop over 1,000,000, sorted before | `list` | 25.4 ms ±5%, baseline | 21.9 ms ±8%, baseline | 28.3 ms ±4%, baseline |
| loop over 1,000,000, sorted before | `array("d")` | 22.5 ms ±3%, 1.13× faster | 15.9 ms ±1%, 1.37× faster | 28.3 ms ±15%, within noise |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| build, floats | `list` | 3.05 MiB | 3.05 MiB | 4.84 MiB |
| build, floats | `array("d")` | 798 KiB | 798 KiB | 798 KiB |
| build, integers up to 99 | `list` | 782 KiB | 782 KiB | 1.44 MiB |
| build, integers up to 99 | `array("q")` | 798 KiB | 798 KiB | 798 KiB |
| build, integers up to 99 | `array("h")` | 200 KiB | 200 KiB | 200 KiB |

## Sources

- [`array`](https://docs.python.org/3.15/library/array.html)

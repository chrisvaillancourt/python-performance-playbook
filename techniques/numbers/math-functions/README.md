# Let `math` and `int` methods do the arithmetic

The standard library has fast versions of common calculations. Compared with the usual Python code:

- `math.sumprod(xs, ys)` (3.12) was 2.84× faster than a loop for the dot product of two lists of 1,000 floats, and it rounds more accurately.
- `x.bit_count()` (3.10) was 4.46× faster than `bin(x).count("1")`.
- `pow(a, b, m)` was 461× faster than `a**b % m`, which computes the huge number first.
- `math.dist(a, b)` was 2.49× faster than writing out the square root.

```python
from math import dist, hypot, prod, sumprod

weighted = sumprod(values, weights)
length = hypot(x, y, z)
```

Python 3.15 adds the module `math.integer` with the functions for whole numbers, such as `gcd`, `comb` and `isqrt`.

## Use it when

- One of these fits. They are also shorter and handle edge cases, such as overflow in `hypot`.

## Don't use it when

- The numbers mix types, or are neither `int` nor `float`. `sumprod` then falls back to a slower path.
- You have many arrays of thousands of numbers. Use [NumPy](../numpy/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| dot product of 1,000 floats | `loop` | 26.2 µs ±1%, baseline | 18.8 µs ±3%, baseline | 31.5 µs ±2%, baseline |
| dot product of 1,000 floats | `sum(x * y for ...)` | 29 µs ±2%, 1.11× slower | 30.3 µs ±2%, 1.61× slower | 34.3 µs ±2%, 1.09× slower |
| dot product of 1,000 floats | `math.sumprod(xs, ys)` | 9.21 µs ±3%, 2.84× faster | 8.82 µs ±2%, 2.13× faster | 8.65 µs ±3%, 3.64× faster |
| count set bits | `bin(x).count("1")` | 8.85 µs ±2%, baseline | 8.25 µs ±1%, baseline | 9.01 µs ±1%, baseline |
| count set bits | `x.bit_count()` | 1.98 µs ±12%, 4.46× faster | 1.43 µs ±2%, 5.75× faster | 2.16 µs ±1%, 4.16× faster |
| modular power | `a**b % m` | 494 µs ±1%, baseline | 481 µs ±2%, baseline | 505 µs ±8%, baseline |
| modular power | `pow(a, b, m)` | 1.07 µs ±3%, 461.08× faster | 1.03 µs ±2%, 467.64× faster | 1.17 µs ±3%, 431.62× faster |
| distance in 3D | `math.sqrt() by hand` | 12.9 µs ±2%, baseline | 11.4 µs ±6%, baseline | 14.5 µs ±1%, baseline |
| distance in 3D | `math.dist(a, b)` | 5.21 µs ±2%, 2.49× faster | 4.56 µs ±2%, 2.51× faster | 5.79 µs ±1%, 2.51× faster |

## Sources

- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod), [`math.dist`](https://docs.python.org/3.15/library/math.html#math.dist)
- [`int.bit_count`](https://docs.python.org/3.15/builtins/stdtypes.html#int.bit_count), [`pow`](https://docs.python.org/3.15/builtins/functions.html#pow)

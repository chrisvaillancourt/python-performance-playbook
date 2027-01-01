# Let `math` and `int` methods do the arithmetic

The standard library has fast versions of common calculations:

- `math.sumprod(xs, ys)` (3.12) was @@ratio: dot product, math.sumprod@@ faster than a loop for two lists of 1,000 floats, and @@ratio: prices × quantities, math.sumprod@@ for floats times integers. It also rounds more accurately. `sum(map(operator.mul, xs, ys))` was @@ratio: dot product, sum(map(operator.mul, xs, ys))@@ faster than the loop.
- `x.bit_count()` (3.10) was @@ratio: count set bits, x.bit_count()@@ faster than `bin(x).count("1")`.
- `pow(a, b, m)` keeps the numbers small, where `a**b % m` computes the huge power first. So the result depends on the exponent: @@ratio: power, exponent 50, pow(a, b, m)@@ at 50, @@ratio: power, exponent 6,789, pow(a, b, m)@@ at 6,789.

`math.dist(a, b)` is short, but hardly a speedup against `math.sqrt(dx * dx + dy * dy + dz * dz)`: @@ratio: distance, points are tuples, math.dist@@ if the points are tuples already, and @@ratio: distance, points are objects, math.dist@@ if you have to make the tuples first.

```python
from math import sumprod

revenue = sumprod(prices, quantities)
remainder = pow(base, exponent, modulus)
```

## Use it when

- One of these fits. They are also shorter.

## Don't use it when

- You only square: `pow(a, 2, m)` was @@ratio: square with a modulus, pow(a, 2, m)@@ than `a * a % m`.
- The numbers are neither `int` nor `float`, such as `Decimal`. `sumprod` then falls back to a slower path.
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

Squares, bits and distances are for 100 numbers or pairs of points, the other powers for one number.

## Sources

- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod), with the fast path for `float` times `int` in [`mathmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/mathmodule.c), and [`math.dist`](https://docs.python.org/3.15/library/math.html#math.dist)
- [`int.bit_count`](https://docs.python.org/3.15/builtins/stdtypes.html#int.bit_count), [`pow`](https://docs.python.org/3.15/builtins/functions.html#pow)

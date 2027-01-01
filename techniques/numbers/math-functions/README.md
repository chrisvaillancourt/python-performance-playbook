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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 39 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| dot product of 1,000 floats | `loop` | 32 µs ±21%, baseline | 25.6 µs ±21%, baseline | 36 µs ±10%, baseline |
| dot product of 1,000 floats | `sum(map(operator.mul, xs, ys))` | 20.7 µs ±20%, 1.55× faster | 18.1 µs ±17%, within noise | 22.1 µs ±35%, 1.63× faster |
| dot product of 1,000 floats | `math.sumprod(xs, ys)` | 9.73 µs ±5%, 3.29× faster | 13.7 µs ±20%, 1.87× faster | 10.4 µs ±18%, 3.45× faster |
| 1,000 prices (float) × quantities (int) | `loop` | 36.7 µs ±22%, baseline | 30 µs ±23%, baseline | 36.3 µs ±6%, baseline |
| 1,000 prices (float) × quantities (int) | `math.sumprod(xs, ys)` | 10.7 µs ±10%, 3.44× faster | 11.6 µs ±22%, 2.59× faster | 10.1 µs ±6%, 3.61× faster |
| count set bits | `bin(x).count("1")` | 10.8 µs ±20%, baseline | 10.1 µs ±26%, baseline | 10.5 µs ±22%, baseline |
| count set bits | `x.bit_count()` | 2.23 µs ±12%, 4.85× faster | 1.58 µs ±8%, 6.43× faster | 3.17 µs ±23%, 3.31× faster |
| square with a modulus | `a * a % m` | 4.26 µs ±18%, baseline | 3.62 µs ±23%, baseline | 5.26 µs ±33%, baseline |
| square with a modulus | `pow(a, 2, m)` | 6.61 µs ±25%, within noise | 4.8 µs ±17%, within noise | 6.06 µs ±26%, within noise |
| power with a modulus, exponent 50 | `a**b % m` | 589 ns ±18%, baseline | 526 ns ±9%, baseline | 651 ns ±17%, baseline |
| power with a modulus, exponent 50 | `pow(a, b, m)` | 417 ns ±6%, 1.41× faster | 484 ns ±23%, within noise | 602 ns ±28%, within noise |
| power with a modulus, exponent 6,789 | `a**b % m` | 508 µs ±2%, baseline | 653 µs ±20%, baseline | 586 µs ±16%, baseline |
| power with a modulus, exponent 6,789 | `pow(a, b, m)` | 1.18 µs ±7%, 430.81× faster | 1.23 µs ±22%, 529.89× faster | 1.44 µs ±21%, 407.29× faster |
| distance in 3D, points are tuples | `math.sqrt(dx * dx + dy * dy + dz * dz)` | 9.69 µs ±29%, baseline | 7.91 µs ±7%, baseline | 13.3 µs ±20%, baseline |
| distance in 3D, points are tuples | `math.dist(a, b)` | 8.23 µs ±25%, within noise | 6.3 µs ±18%, within noise | 10.1 µs ±18%, within noise |
| distance in 3D, points are objects | `math.sqrt(dx * dx + dy * dy + dz * dz)` | 11.3 µs ±23%, baseline | 7.07 µs ±6%, baseline | 14.3 µs ±26%, baseline |
| distance in 3D, points are objects | `math.dist((a.x, a.y, a.z), ...)` | 10.8 µs ±19%, within noise | 9.21 µs ±21%, within noise | 13.1 µs ±19%, within noise |

Squares, bits and distances are for 100 numbers or pairs of points, the other powers for one number.

## Sources

- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod), with the fast path for `float` times `int` in [`mathmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/mathmodule.c), and [`math.dist`](https://docs.python.org/3.15/library/math.html#math.dist)
- [`int.bit_count`](https://docs.python.org/3.15/builtins/stdtypes.html#int.bit_count), [`pow`](https://docs.python.org/3.15/builtins/functions.html#pow)

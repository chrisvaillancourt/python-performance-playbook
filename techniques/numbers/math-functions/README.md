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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 27 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| dot product of 1,000 floats | `loop` | 27.4 µs ±8%, baseline | 19.7 µs ±2%, baseline | 38.2 µs ±23%, baseline |
| dot product of 1,000 floats | `sum(map(operator.mul, xs, ys))` | 16.1 µs ±5%, 1.70× faster | 16.8 µs ±15%, within noise | 22 µs ±25%, 1.74× faster |
| dot product of 1,000 floats | `math.sumprod(xs, ys)` | 9.32 µs ±3%, 2.94× faster | 9.96 µs ±17%, 1.98× faster | 9.83 µs ±25%, 3.88× faster |
| 1,000 prices (float) × quantities (int) | `loop` | 28.9 µs ±1%, baseline | 21.8 µs ±1%, baseline | 38.1 µs ±24%, baseline |
| 1,000 prices (float) × quantities (int) | `math.sumprod(xs, ys)` | 9.87 µs ±1%, 2.93× faster | 10.8 µs ±20%, 2.03× faster | 12.3 µs ±37%, 3.08× faster |
| count set bits | `bin(x).count("1")` | 9.41 µs ±15%, baseline | 8.52 µs ±2%, baseline | 9.7 µs ±9%, baseline |
| count set bits | `x.bit_count()` | 2.05 µs ±5%, 4.59× faster | 1.61 µs ±17%, 5.30× faster | 2.81 µs ±26%, 3.44× faster |
| square with a modulus | `a * a % m` | 3.97 µs ±16%, baseline | 3.19 µs ±4%, baseline | 4.26 µs ±9%, baseline |
| square with a modulus | `pow(a, 2, m)` | 4.69 µs ±0%, 1.18× slower | 4.74 µs ±24%, 1.49× slower | 5.39 µs ±20%, within noise |
| power with a modulus, exponent 50 | `a**b % m` | 493 ns ±8%, baseline | 501 ns ±12%, baseline | 560 ns ±17%, baseline |
| power with a modulus, exponent 50 | `pow(a, b, m)` | 394 ns ±2%, 1.25× faster | 395 ns ±9%, 1.27× faster | 445 ns ±12%, within noise |
| power with a modulus, exponent 6,789 | `a**b % m` | 519 µs ±10%, baseline | 541 µs ±14%, baseline | 539 µs ±15%, baseline |
| power with a modulus, exponent 6,789 | `pow(a, b, m)` | 1.12 µs ±2%, 463.01× faster | 1.51 µs ±29%, 358.51× faster | 1.21 µs ±9%, 446.62× faster |
| distance in 3D, points are tuples | `math.sqrt(dx * dx + dy * dy + dz * dz)` | 8.55 µs ±3%, baseline | 7.7 µs ±4%, baseline | 11.9 µs ±21%, baseline |
| distance in 3D, points are tuples | `math.dist(a, b)` | 6.6 µs ±1%, 1.30× faster | 6.27 µs ±16%, 1.23× faster | 7.5 µs ±3%, 1.58× faster |
| distance in 3D, points are objects | `math.sqrt(dx * dx + dy * dy + dz * dz)` | 8.96 µs ±14%, baseline | 7.46 µs ±18%, baseline | 11.2 µs ±2%, baseline |
| distance in 3D, points are objects | `math.dist((a.x, a.y, a.z), ...)` | 9.67 µs ±1%, within noise | 8.9 µs ±14%, within noise | 11.3 µs ±13%, within noise |

Squares, bits and distances are for 100 numbers or pairs of points, the other powers for one number.

## Sources

- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod), with the fast path for `float` times `int` in [`mathmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/mathmodule.c), and [`math.dist`](https://docs.python.org/3.15/library/math.html#math.dist)
- [`int.bit_count`](https://docs.python.org/3.15/builtins/stdtypes.html#int.bit_count), [`pow`](https://docs.python.org/3.15/builtins/functions.html#pow)

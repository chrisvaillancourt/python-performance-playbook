# Pass the collection itself to `sum`, `min` and `any`

A built-in is fast when it gets the data directly: `sum(xs)` was 2.97× faster than a loop. Put a generator expression in between and the gain is gone. `sum(x for x in xs)` was 1.38× slower than the plain loop, and `any(x < 0 for x in xs)` was 1.50× slower when nothing matched.

```python
total = sum(prices)  # best
has_negative = min(prices) < 0  # one pass in C

for price in prices:  # beats any(price < 0 for price in prices)
    if price < 0:
        break
```

The reason is that the built-in has to resume the generator for each item. The JIT widens the gap, because it speeds up the loop and not the generator.

## Use it when

- The values already sit in a list, tuple or array. Pass it as it is.
- A hot function uses `any`, `all` or `sum` with a generator expression over many items. Try the loop.

## Don't use it when

- The code isn't hot. `any(x < 0 for x in xs)` says what it means, and it costs about 8 ns more for each item than the loop.
- The match usually comes early. Then `any` stops early too, and `min` has to read everything.
- You have large arrays of numbers. Use [NumPy](../../numbers/numpy/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| add them up | `loop` | 107 µs ±2%, baseline | 74.3 µs ±2%, baseline | 123 µs ±2%, baseline |
| add them up | `sum(x for x in xs)` | 148 µs ±1%, 1.38× slower | 184 µs ±10%, 2.47× slower | 193 µs ±2%, 1.56× slower |
| add them up | `sum(xs)` | 36.2 µs ±1%, 2.97× faster | 35.9 µs ±1%, 2.07× faster | 40.3 µs ±3%, 3.06× faster |
| is any negative? (none is) | `loop with return` | 151 µs ±0%, baseline | 126 µs ±0%, baseline | 162 µs ±2%, baseline |
| is any negative? (none is) | `any(x < 0 for x in xs)` | 227 µs ±0%, 1.50× slower | 166 µs ±0%, 1.32× slower | 237 µs ±1%, 1.46× slower |
| is any negative? (none is) | `min(xs) < 0` | 74.8 µs ±1%, 2.02× faster | 74.8 µs ±1%, 1.69× faster | 81.1 µs ±2%, 1.99× faster |
| sum of squares | `loop` | 140 µs ±1%, baseline | 82.1 µs ±2%, baseline | 197 µs ±1%, baseline |
| sum of squares | `sum(x * x for x in xs)` | 180 µs ±2%, 1.28× slower | 188 µs ±2%, 2.28× slower | 239 µs ±2%, 1.21× slower |
| sum of squares | `sum([x * x for x in xs])` | 203 µs ±13%, 1.45× slower | 154 µs ±2%, 1.87× slower | 250 µs ±2%, 1.27× slower |

There are 10,000 floats.

## Sources

- [`sum`](https://docs.python.org/3.15/builtins/functions.html#sum), [`any`](https://docs.python.org/3.15/builtins/functions.html#any)

# Pass the collection itself to `sum`, `min` and `any`

A built-in is fast when it gets the data directly: `sum(xs)` was @@ratio: add them up / sum(xs)@@ faster than a loop. Put a generator expression in between and the gain is gone. `sum(x for x in xs)` was @@ratio: add them up / sum(x for x in xs)@@ slower than the plain loop, and `any(x < 0 for x in xs)` was @@ratio: is any negative? (none is) / any(x < 0 for x in xs)@@ slower when nothing matched. The generator has to be resumed for each item.

To add up products, use [`math.sumprod`](../../numbers/math-functions/README.md) (3.12). It was @@ratio: sum of squares / math.sumprod(xs, xs)@@ faster than the loop.

```python
total = sum(prices)  # best
squares = math.sumprod(xs, xs)
has_negative = min(prices, default=0) < 0  # one pass in C, but not if there may be a NaN

for price in prices:  # beats any(price < 0 for price in prices)
    if price < 0:
        break
```

## Use it when

- The values already sit in a list, tuple or array. Pass it as it is.
- A hot function uses `any`, `all` or `sum` with a generator expression over many items. Try the loop.

## Don't use it when

- The code isn't hot. `any(x < 0 for x in xs)` says what it means, and costs only a few nanoseconds more for each item.
- The match usually comes early. `min` always reads everything: with a match at item 1,001 of 10,001, it was @@ratio: is any negative? (number 1,001 is) / min(xs, default=0) < 0@@ slower than the loop.
- There may be a NaN. `min([nan, -1.0]) < 0` is `False`. Without `default`, `min` also fails for an empty list.
- The last digit must not change. `sum` and `sumprod` round floats better than a loop: ten times 0.1 gives 1.0, and not 0.9999999999999999.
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

There are 10,000 floats, all of them multiples of 0.5, which add up without rounding.

## Sources

- [`sum`](https://docs.python.org/3.15/builtins/functions.html#sum), [`any`](https://docs.python.org/3.15/builtins/functions.html#any), [`min`](https://docs.python.org/3.15/builtins/functions.html#min)
- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod)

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 30 of 39 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| add them up | `loop` | 112 µs ±10%, baseline | 92.9 µs ±26%, baseline | 131 µs ±4%, baseline |
| add them up | `sum(x for x in xs)` | 156 µs ±6%, 1.39× slower | 263 µs ±29%, 2.83× slower | 198 µs ±5%, 1.52× slower |
| add them up | `sum(xs)` | 41.1 µs ±16%, 2.72× faster | 39.2 µs ±20%, 2.37× faster | 45.9 µs ±16%, 2.84× faster |
| is any negative? (none is) | `loop with return` | 178 µs ±20%, baseline | 170 µs ±29%, baseline | 212 µs ±15%, baseline |
| is any negative? (none is) | `any(x < 0 for x in xs)` | 236 µs ±9%, 1.32× slower | 214 µs ±27%, within noise | 341 µs ±21%, 1.61× slower |
| is any negative? (none is) | `min(xs, default=0) < 0` | 80.4 µs ±14%, 2.22× faster | 105 µs ±27%, within noise | 105 µs ±23%, 2.02× faster |
| is any negative? (number 1,001 is) | `loop with return` | 15.8 µs ±4%, baseline | 19.2 µs ±26%, baseline | 20.8 µs ±22%, baseline |
| is any negative? (number 1,001 is) | `any(x < 0 for x in xs)` | 23.4 µs ±2%, 1.48× slower | 24.8 µs ±25%, within noise | 34.2 µs ±25%, 1.64× slower |
| is any negative? (number 1,001 is) | `min(xs, default=0) < 0` | 79 µs ±11%, 5.00× slower | 92.4 µs ±27%, 4.82× slower | 98.6 µs ±22%, 4.74× slower |
| sum of squares | `loop` | 149 µs ±11%, baseline | 110 µs ±29%, baseline | 308 µs ±22%, baseline |
| sum of squares | `sum(x * x for x in xs)` | 200 µs ±22%, within noise | 225 µs ±23%, 2.06× slower | 275 µs ±21%, within noise |
| sum of squares | `sum([x * x for x in xs])` | 202 µs ±2%, 1.36× slower | 207 µs ±24%, 1.89× slower | 308 µs ±19%, within noise |
| sum of squares | `math.sumprod(xs, xs)` | 91.6 µs ±6%, 1.62× faster | 104 µs ±23%, within noise | 104 µs ±27%, 2.96× faster |

There are 10,000 floats, all of them multiples of 0.5, which add up without rounding.

## Sources

- [`sum`](https://docs.python.org/3.15/builtins/functions.html#sum), [`any`](https://docs.python.org/3.15/builtins/functions.html#any), [`min`](https://docs.python.org/3.15/builtins/functions.html#min)
- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod)

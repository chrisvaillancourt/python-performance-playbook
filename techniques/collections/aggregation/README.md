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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 26 of 39 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| add them up | `loop` | 109 µs ±9%, baseline | 76.7 µs ±15%, baseline | 143 µs ±23%, baseline |
| add them up | `sum(x for x in xs)` | 155 µs ±11%, 1.42× slower | 205 µs ±24%, 2.68× slower | 227 µs ±22%, 1.59× slower |
| add them up | `sum(xs)` | 41.5 µs ±23%, 2.62× faster | 37 µs ±6%, 2.07× faster | 44.6 µs ±18%, 3.21× faster |
| is any negative? (none is) | `loop with return` | 154 µs ±3%, baseline | 131 µs ±9%, baseline | 177 µs ±8%, baseline |
| is any negative? (none is) | `any(x < 0 for x in xs)` | 232 µs ±5%, 1.51× slower | 175 µs ±15%, 1.34× slower | 252 µs ±4%, 1.42× slower |
| is any negative? (none is) | `min(xs, default=0) < 0` | 80.8 µs ±22%, 1.91× faster | 90.7 µs ±30%, 1.45× faster | 82.4 µs ±2%, 2.15× faster |
| is any negative? (number 1,001 is) | `loop with return` | 15.9 µs ±16%, baseline | 14.4 µs ±17%, baseline | 17 µs ±1%, baseline |
| is any negative? (number 1,001 is) | `any(x < 0 for x in xs)` | 23.5 µs ±5%, 1.48× slower | 18.3 µs ±19%, within noise | 28.6 µs ±29%, 1.68× slower |
| is any negative? (number 1,001 is) | `min(xs, default=0) < 0` | 76.9 µs ±5%, 4.84× slower | 90.3 µs ±26%, 6.25× slower | 85.3 µs ±15%, 5.02× slower |
| sum of squares | `loop` | 147 µs ±14%, baseline | 93.4 µs ±20%, baseline | 260 µs ±28%, baseline |
| sum of squares | `sum(x * x for x in xs)` | 183 µs ±4%, 1.24× slower | 208 µs ±16%, 2.23× slower | 277 µs ±22%, within noise |
| sum of squares | `sum([x * x for x in xs])` | 206 µs ±12%, 1.40× slower | 181 µs ±21%, 1.94× slower | 270 µs ±11%, within noise |
| sum of squares | `math.sumprod(xs, xs)` | 89.8 µs ±3%, 1.64× faster | 95.5 µs ±16%, within noise | 92.5 µs ±13%, 2.81× faster |

There are 10,000 floats, all of them multiples of 0.5, which add up without rounding.

## Sources

- [`sum`](https://docs.python.org/3.15/builtins/functions.html#sum), [`any`](https://docs.python.org/3.15/builtins/functions.html#any), [`min`](https://docs.python.org/3.15/builtins/functions.html#min)
- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod)

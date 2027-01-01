# Use `statistics.fmean`, not `mean`

`statistics.mean` took @@time: mean of 1,000, statistics.mean@@ for 1,000 floats, because it adds them up as exact fractions. `statistics.fmean` was @@ratio: mean of 1,000, fmean@@ faster and gave the same result up to nine decimals. For ten floats it was @@ratio: mean of 10, fmean@@. `sum(xs) / len(xs)` was @@compare: mean of 1,000 and of 10, sum against fmean@@ faster still. Since Python 3.12, `sum` corrects the rounding errors of floats too.

`statistics.stdev` is slow for the same reason. The formula has a fast spelling: the deviation is the distance between the numbers and their mean, and `math.dist` computes that in C. It was @@ratio: standard deviation of 1,000, math.dist@@ faster, where a comprehension with `math.fsum` gained @@ratio: the same case, math.fsum@@.

`statistics.quantiles` is fine. It sorts the numbers, and that takes most of its time. Sorting them once and computing only the three percentiles you need was @@ratio: p50, p95 and p99, sort once, or "within noise"@@.

```python
mean = statistics.fmean(times)  # not statistics.mean

count = len(times)  # instead of statistics.stdev, if it is hot
deviation = math.dist(times, [mean] * count) / math.sqrt(count - 1)
```

## Use it when

- The numbers are floats. Use `fmean` always. Use `sum(xs) / len(xs)` and `math.dist` if a report computes them for thousands of groups.

## Don't use it when

- The numbers are `Fraction` or `Decimal`, or the result must be exact. `statistics.mean` is made for that.
- A group can be empty or have one value. `fmean` and `stdev` raise `StatisticsError`, and the formulas `ZeroDivisionError`.
- The data is in a NumPy array already. [NumPy](../numpy/README.md) has `mean`, `std` and `percentile`. Mind the definitions: `numpy.std` divides by n unless you pass `ddof=1`, and `numpy.percentile` interpolates in another way than `statistics.quantiles` by default.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| mean | `statistics.mean` | 351 µs ±21%, baseline | 357 µs ±19%, baseline | 339 µs ±18%, baseline |
| mean | `statistics.fmean` | 10.1 µs ±25%, 34.91× faster | 10.9 µs ±21%, 32.68× faster | 9.52 µs ±26%, 35.63× faster |
| mean | `math.fsum(xs) / len(xs)` | 8.32 µs ±18%, 42.24× faster | 9.89 µs ±23%, 36.05× faster | 8.38 µs ±19%, 40.48× faster |
| standard deviation | `statistics.stdev` | 462 µs ±21%, baseline | 607 µs ±26%, baseline | 501 µs ±17%, baseline |
| standard deviation | `a comprehension and math.fsum` | 76.2 µs ±17%, 6.06× faster | 89.1 µs ±23%, 6.82× faster | 104 µs ±28%, 4.81× faster |
| p50, p95 and p99 | `statistics.quantiles(xs, n=100)` | 67 µs ±17%, baseline | 62.9 µs ±15%, baseline | 72.5 µs ±17%, baseline |
| p50, p95 and p99 | `sort once, compute three` | 60.7 µs ±16%, within noise | 59.5 µs ±18%, within noise | 52.7 µs ±2%, 1.38× faster |

The variants give the same results up to nine decimals. To get the same percentiles as `statistics.quantiles`, the benchmark also interpolates between two values.

## Sources

- [`statistics`](https://docs.python.org/3.15/library/statistics.html)
- [`sum`](https://docs.python.org/3.15/library/functions.html#sum), on its better accuracy since 3.12
- [`math.dist`](https://docs.python.org/3.15/library/math.html#math.dist)

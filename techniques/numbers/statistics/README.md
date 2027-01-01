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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| mean of 1,000 | `statistics.mean` | 302 µs ±24%, baseline | 280 µs ±3%, baseline | 282 µs ±1%, baseline |
| mean of 1,000 | `statistics.fmean` | 7.57 µs ±2%, 39.85× faster | 7.47 µs ±2%, 37.45× faster | 7.11 µs ±1%, 39.59× faster |
| mean of 1,000 | `sum(xs) / len(xs)` | 3.88 µs ±2%, 77.65× faster | 3.82 µs ±9%, 73.17× faster | 4.27 µs ±4%, 66.01× faster |
| mean of 10 | `statistics.mean` | 9.11 µs ±4%, baseline | 8.58 µs ±3%, baseline | 9.77 µs ±3%, baseline |
| mean of 10 | `statistics.fmean` | 320 ns ±3%, 28.48× faster | 292 ns ±3%, 29.37× faster | 317 ns ±2%, 30.84× faster |
| mean of 10 | `sum(xs) / len(xs)` | 256 ns ±2%, 35.59× faster | 239 ns ±7%, 35.95× faster | 267 ns ±2%, 36.56× faster |
| standard deviation of 1,000 | `statistics.stdev` | 389 µs ±3%, baseline | 417 µs ±2%, baseline | 416 µs ±2%, baseline |
| standard deviation of 1,000 | `a comprehension and math.fsum` | 69.7 µs ±2%, 5.59× faster | 61.6 µs ±2%, 6.77× faster | 73.7 µs ±2%, 5.65× faster |
| standard deviation of 1,000 | `math.dist(xs, [mean] * n) / sqrt(n - 1)` | 13.3 µs ±2%, 29.32× faster | 13.2 µs ±2%, 31.50× faster | 14.6 µs ±1%, 28.48× faster |
| standard deviation of 10 | `statistics.stdev` | 20.6 µs ±2%, baseline | 19.4 µs ±2%, baseline | 22.6 µs ±2%, baseline |
| standard deviation of 10 | `a comprehension and math.fsum` | 938 ns ±2%, 21.97× faster | 873 ns ±2%, 22.24× faster | 1.02 µs ±12%, 22.09× faster |
| standard deviation of 10 | `math.dist(xs, [mean] * n) / sqrt(n - 1)` | 557 ns ±2%, 37.01× faster | 532 ns ±3%, 36.49× faster | 589 ns ±2%, 38.41× faster |
| p50, p95 and p99 of 1,000 | `statistics.quantiles(xs, n=100)` | 59.3 µs ±2%, baseline | 55.3 µs ±2%, baseline | 63.3 µs ±2%, baseline |
| p50, p95 and p99 of 1,000 | `sort once, compute three` | 48.8 µs ±2%, 1.22× faster | 48.4 µs ±2%, 1.14× faster | 52.3 µs ±2%, 1.21× faster |

The variants give the same results up to nine decimals. To get the same percentiles as `statistics.quantiles`, the benchmark also interpolates between two values.

## Sources

- [`statistics`](https://docs.python.org/3.15/library/statistics.html)
- [`sum`](https://docs.python.org/3.15/library/functions.html#sum), on its better accuracy since 3.12
- [`math.dist`](https://docs.python.org/3.15/library/math.html#math.dist)

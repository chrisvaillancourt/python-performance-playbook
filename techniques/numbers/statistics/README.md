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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 14 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| mean of 1,000 | `statistics.mean` | 283 µs ±2%, baseline | 289 µs ±5%, baseline | 306 µs ±9%, baseline |
| mean of 1,000 | `statistics.fmean` | 7.77 µs ±1%, 36.42× faster | 7.99 µs ±12%, 36.22× faster | 7.58 µs ±2%, 40.44× faster |
| mean of 1,000 | `sum(xs) / len(xs)` | 3.97 µs ±1%, 71.23× faster | 3.99 µs ±5%, 72.51× faster | 5.03 µs ±20%, 60.93× faster |
| mean of 10 | `statistics.mean` | 9.26 µs ±1%, baseline | 8.96 µs ±6%, baseline | 10.3 µs ±10%, baseline |
| mean of 10 | `statistics.fmean` | 321 ns ±1%, 28.87× faster | 299 ns ±3%, 29.95× faster | 356 ns ±16%, 28.96× faster |
| mean of 10 | `sum(xs) / len(xs)` | 260 ns ±1%, 35.60× faster | 255 ns ±14%, 35.20× faster | 323 ns ±26%, 31.93× faster |
| standard deviation of 1,000 | `statistics.stdev` | 395 µs ±2%, baseline | 439 µs ±2%, baseline | 474 µs ±19%, baseline |
| standard deviation of 1,000 | `a comprehension and math.fsum` | 70.9 µs ±1%, 5.57× faster | 65.6 µs ±14%, 6.68× faster | 76.9 µs ±4%, 6.16× faster |
| standard deviation of 1,000 | `math.dist(xs, [mean] * n) / sqrt(n - 1)` | 13.9 µs ±1%, 28.50× faster | 13.8 µs ±2%, 31.88× faster | 15.8 µs ±14%, 30.06× faster |
| standard deviation of 10 | `statistics.stdev` | 22 µs ±6%, baseline | 20.7 µs ±9%, baseline | 25.6 µs ±17%, baseline |
| standard deviation of 10 | `a comprehension and math.fsum` | 1.09 µs ±21%, 20.25× faster | 889 ns ±1%, 23.25× faster | 1.17 µs ±21%, 21.79× faster |
| standard deviation of 10 | `math.dist(xs, [mean] * n) / sqrt(n - 1)` | 618 ns ±14%, 35.60× faster | 556 ns ±3%, 37.15× faster | 732 ns ±21%, 34.93× faster |
| p50, p95 and p99 of 1,000 | `statistics.quantiles(xs, n=100)` | 62.3 µs ±7%, baseline | 59.1 µs ±5%, baseline | 71.3 µs ±20%, baseline |
| p50, p95 and p99 of 1,000 | `sort once, compute three` | 51.8 µs ±6%, 1.20× faster | 52.3 µs ±5%, 1.13× faster | 54.2 µs ±4%, 1.31× faster |

The variants give the same results up to nine decimals. To get the same percentiles as `statistics.quantiles`, the benchmark also interpolates between two values.

## Sources

- [`statistics`](https://docs.python.org/3.15/library/statistics.html)
- [`sum`](https://docs.python.org/3.15/library/functions.html#sum), on its better accuracy since 3.12
- [`math.dist`](https://docs.python.org/3.15/library/math.html#math.dist)

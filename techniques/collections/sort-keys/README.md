# Sort with a simple `key`, and keep the values one type

A `key` function runs once for each item. A comparison function wrapped in `functools.cmp_to_key` runs once for each comparison, and was @@ratio: 10,000 records / key=cmp_to_key@@ slower for 10,000 records. `itemgetter` was @@ratio: 10,000 records / key=itemgetter@@ faster than a lambda that does the same.

The type of the keys matters too, because `sort` has fast comparisons that work only when all of them have the same type. For a list of integers mixed with floats, `key=float` was @@ratio: 10,000 integers and floats / sorted(xs, key=float)@@ faster than no key, and it keeps the values as they are. Converting the values themselves with `sorted(map(float, xs))` gave @@ratio: 10,000 integers and floats / sorted(map(float, xs))@@.

```python
from operator import attrgetter, itemgetter

orders.sort(key=attrgetter("total"), reverse=True)
rows.sort(key=itemgetter("country", "city"))
prices.sort(key=float)  # integers mixed with floats
```

To sort by one field ascending and another descending, sort twice, by the least important key first. The sort is stable, so the second pass keeps the order of the first where the keys are equal.

## Use it when

- You sort thousands of records, or sort on every request.
- You have old code with `cmp_to_key`. A key or a tuple of keys can nearly always replace it.

## Don't use it when

- The order can't be expressed as a key, for example when the rule needs both items. That is what `cmp_to_key` is for.
- You only need the first few. Use [`heapq.nlargest`](../top-k/README.md).
- `key=float`: there are integers above `2**53`. `float` rounds them, so close ones may end up in the wrong order.

Don't avoid sorting data that is already sorted. It takes one pass and was @@ratio: 10,000 integers / already in order@@ faster than sorting random numbers.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10,000 records | `key=lambda` | 1.33 ms ±2%, baseline | 1.35 ms ±2%, baseline | 1.4 ms ±2%, baseline |
| 10,000 records | `key=itemgetter` | 1.19 ms ±1%, 1.12× faster | 1.21 ms ±4%, 1.11× faster | 1.29 ms ±1%, 1.09× faster |
| 10,000 records | `key=cmp_to_key` | 7.7 ms ±1%, 5.79× slower | 9.11 ms ±2%, 6.75× slower | 7.7 ms ±1%, 5.49× slower |
| 10,000 integers | `random order` | 977 µs ±2%, baseline | 999 µs ±1%, baseline | 1.03 ms ±6%, baseline |
| 10,000 integers | `already in order` | 49.8 µs ±6%, 19.62× faster | 51.8 µs ±3%, 19.27× faster | 54.5 µs ±1%, 18.91× faster |
| 10,000 integers and floats | `sorted(xs)` | 2.35 ms ±2%, baseline | 2.37 ms ±2%, baseline | 2.42 ms ±1%, baseline |
| 10,000 integers and floats | `sorted(xs, key=float)` | 1.23 ms ±2%, 1.91× faster | 1.25 ms ±3%, 1.90× faster | 1.3 ms ±2%, 1.87× faster |
| 10,000 integers and floats | `sorted(map(float, xs))` | 1.12 ms ±1%, 2.10× faster | 1.09 ms ±2%, 2.18× faster | 1.21 ms ±1%, 2.01× faster |

## Sources

- [Sorting Techniques](https://docs.python.org/3.15/howto/sorting.html)
- [`operator.itemgetter`](https://docs.python.org/3.15/library/operator.html#operator.itemgetter)

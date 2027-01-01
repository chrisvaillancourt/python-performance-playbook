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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10,000 records | `key=lambda` | 1.35 ms ±2%, baseline | 1.38 ms ±1%, baseline | 1.43 ms ±1%, baseline |
| 10,000 records | `key=itemgetter` | 1.23 ms ±1%, 1.09× faster | 1.23 ms ±3%, 1.13× faster | 1.37 ms ±5%, within noise |
| 10,000 records | `key=cmp_to_key` | 8 ms ±1%, 5.94× slower | 9.21 ms ±1%, 6.66× slower | 7.96 ms ±1%, 5.58× slower |
| 10,000 numbers | `integers` | 971 µs ±2%, baseline | 1 ms ±1%, baseline | 1.03 ms ±0%, baseline |
| 10,000 numbers | `integers and floats` | 2.38 ms ±6%, 2.45× slower | 2.41 ms ±0%, 2.40× slower | 2.44 ms ±0%, 2.38× slower |
| 10,000 numbers | `already in order` | 51.2 µs ±2%, 18.99× faster | 52.6 µs ±3%, 19.10× faster | 55 µs ±1%, 18.66× faster |

## Sources

- [Sorting Techniques](https://docs.python.org/3.15/howto/sorting.html)
- [`operator.itemgetter`](https://docs.python.org/3.15/library/operator.html#operator.itemgetter)

# Use `heapq.nlargest` for a few out of thousands, and sort otherwise

`heapq.nlargest(10, numbers)` was @@ratio: largest 10 of 10,000 / heapq.nlargest(k, xs)@@ faster than sorting all 10,000 numbers, and @@ratio: largest 10 of 10,000 orders / heapq.nlargest(k, orders, key=...)@@ faster for records with a `key`. The gain shrinks with the size: it was @@ratio: largest 10 of 1,000 / heapq.nlargest(k, xs)@@ for 10 of 1,000 numbers, and for 10 of 100 `nlargest` was @@ratio: largest 10 of 100 / heapq.nlargest(k, xs)@@ slower.

It also shrinks with the share. For the largest 1,000 of 10,000 the two were close, and for the largest 5,000 `nlargest` was @@ratio: largest 5,000 of 10,000 / heapq.nlargest(k, xs)@@ slower. So use `sorted()` if you have only hundreds of items, or want more than about a tenth of them.

```python
import heapq

best = heapq.nlargest(10, orders, key=lambda order: order.total)
best_one = max(orders, key=lambda order: order.total)

heapq.heappush_max(heap, priority)  # 3.14 and later: a heap with the largest on top
priority = heapq.heappop_max(heap)
```

Python 3.14 added max-heap functions. They replace the trick of pushing negated numbers and were @@ratio: push and pop 2,000, largest first / heappush_max(heap, x)@@ faster. They also work for values that can't be negated, such as strings and tuples.

## Use it when

- You want a small share of a large collection, or of a generator that you don't want to hold in memory.
- You take the largest item again and again while adding new ones.

## Don't use it when

- You want one item. Use `max()` or `min()`.
- The data is already sorted or nearly sorted. `sorted()` notices that and takes one pass.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 9 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| largest 10 of 100 | `sorted(xs, reverse=True)[:k]` | 2.05 µs ±0%, baseline | 2.54 µs ±26%, baseline | 2.14 µs ±1%, baseline |
| largest 10 of 100 | `heapq.nlargest(k, xs)` | 5.28 µs ±1%, 2.57× slower | 5.31 µs ±24%, 2.09× slower | 5.64 µs ±4%, 2.63× slower |
| largest 10 of 1,000 | `sorted(xs, reverse=True)[:k]` | 53.7 µs ±1%, baseline | 58.5 µs ±15%, baseline | 55.7 µs ±1%, baseline |
| largest 10 of 1,000 | `heapq.nlargest(k, xs)` | 19.5 µs ±1%, 2.75× faster | 16.7 µs ±12%, 3.51× faster | 20.2 µs ±0%, 2.76× faster |
| largest 10 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.02 ms ±0%, baseline | 1.08 ms ±12%, baseline | 1.04 ms ±0%, baseline |
| largest 10 of 10,000 | `heapq.nlargest(k, xs)` | 122 µs ±2%, 8.32× faster | 91.8 µs ±6%, 11.73× faster | 127 µs ±1%, 8.18× faster |
| largest 10 of 10,000 orders | `sorted(orders, key=..., reverse=True)[:k]` | 1.41 ms ±1%, baseline | 1.48 ms ±4%, baseline | 1.44 ms ±1%, baseline |
| largest 10 of 10,000 orders | `heapq.nlargest(k, orders, key=...)` | 356 µs ±1%, 3.95× faster | 283 µs ±1%, 5.25× faster | 367 µs ±1%, 3.93× faster |
| largest 1,000 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.02 ms ±2%, baseline | 1.02 ms ±1%, baseline | 1.04 ms ±0%, baseline |
| largest 1,000 of 10,000 | `heapq.nlargest(k, xs)` | 924 µs ±8%, 1.11× faster | 863 µs ±2%, 1.18× faster | 943 µs ±0%, 1.11× faster |
| largest 5,000 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.03 ms ±1%, baseline | 1.04 ms ±4%, baseline | 1.08 ms ±8%, baseline |
| largest 5,000 of 10,000 | `heapq.nlargest(k, xs)` | 2.88 ms ±20%, 2.80× slower | 2.66 ms ±13%, 2.55× slower | 2.65 ms ±1%, 2.45× slower |
| push and pop 2,000, largest first | `heappush(heap, -x)` | 369 µs ±5%, baseline | 336 µs ±2%, baseline | 414 µs ±1%, baseline |
| push and pop 2,000, largest first | `heappush_max(heap, x)` | 345 µs ±20%, within noise | 307 µs ±16%, within noise | 370 µs ±1%, 1.12× faster |

The numbers are in random order.

## Sources

- [`heapq`](https://docs.python.org/3.15/library/heapq.html)
- [What's New in Python 3.14: `heapq`](https://docs.python.org/3.15/whatsnew/3.14.html#heapq)

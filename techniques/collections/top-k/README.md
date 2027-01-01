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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| largest 10 | `sorted(xs, reverse=True)[:k]` | 982 µs ±2%, baseline | 968 µs ±1%, baseline | 993 µs ±2%, baseline |
| largest 10 | `heapq.nlargest(k, xs)` | 116 µs ±2%, 8.44× faster | 86.9 µs ±2%, 11.13× faster | 121 µs ±1%, 8.23× faster |
| largest 1,000 | `sorted(xs, reverse=True)[:k]` | 966 µs ±1%, baseline | 965 µs ±1%, baseline | 996 µs ±2%, baseline |
| largest 1,000 | `heapq.nlargest(k, xs)` | 855 µs ±1%, 1.13× faster | 803 µs ±1%, 1.20× faster | 915 µs ±2%, 1.09× faster |
| largest 5,000 | `sorted(xs, reverse=True)[:k]` | 985 µs ±2%, baseline | 977 µs ±1%, baseline | 1 ms ±2%, baseline |
| largest 5,000 | `heapq.nlargest(k, xs)` | 2.44 ms ±5%, 2.48× slower | 2.33 ms ±2%, 2.39× slower | 2.47 ms ±1%, 2.47× slower |
| push and pop 2,000, largest first | `heappush(heap, -x)` | 346 µs ±2%, baseline | 317 µs ±1%, baseline | 392 µs ±1%, baseline |
| push and pop 2,000, largest first | `heappush_max(heap, x)` | 302 µs ±1%, 1.15× faster | 282 µs ±1%, 1.12× faster | 350 µs ±1%, 1.12× faster |

The numbers are in random order.

## Sources

- [`heapq`](https://docs.python.org/3.15/library/heapq.html)
- [What's New in Python 3.14: `heapq`](https://docs.python.org/3.15/whatsnew/3.14.html#heapq)

# Use `heapq.nlargest` for a few out of hundreds or more, and sort otherwise

`heapq.nlargest(10, numbers)` was @@default: largest 10 of 10,000 / heapq.nlargest(k, xs)@@ than sorting all 10,000 numbers, and @@default: largest 10 of 10,000 orders / heapq.nlargest(k, orders, key=...)@@ for records with a `key`. The gain shrinks with the size: for 10 of 1,000 numbers `nlargest` was @@default: largest 10 of 1,000 / heapq.nlargest(k, xs)@@, for 10 of 300 @@default: largest 10 of 300 / heapq.nlargest(k, xs)@@, and for 10 of 100 the two were about level (@@default: largest 10 of 100 / heapq.nlargest(k, xs)@@).

It also shrinks with the share. For the largest 1,000 of 10,000 the two were close, and for the largest 5,000 `nlargest` was @@default: largest 5,000 of 10,000 / heapq.nlargest(k, xs)@@. So use `sorted()` if you have about a hundred items or fewer, or want more than about a tenth of them.

```python
import heapq

best = heapq.nlargest(10, orders, key=lambda order: order.total)
best_one = max(orders, key=lambda order: order.total)

heapq.heappush_max(heap, priority)  # 3.14 and later: a heap with the largest on top
priority = heapq.heappop_max(heap)
```

Python 3.14 added max-heap functions. They replace the trick of pushing negated numbers and were @@default: push and pop 2,000, largest first / heappush_max(heap, x)@@. They also work for values that can't be negated, such as strings and tuples.

## Use it when

- You want a small share of a large collection, or of a generator that you don't want to hold in memory.
- You take the largest item again and again while adding new ones.

## Don't use it when

- You want one item. Use `max()` or `min()`.
- The data is already sorted or nearly sorted. `sorted()` notices that and takes one pass.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 42 timings varies by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| largest 10 of 100 | `sorted(xs, reverse=True)[:k]` | 2.13 µs ±11%, baseline | 2.05 µs ±1%, baseline | 2.08 µs ±2%, baseline |
| largest 10 of 100 | `heapq.nlargest(k, xs)` | 5.29 µs ±1%, 2.49× slower | 4.54 µs ±1%, 2.22× slower | 5.43 µs ±7%, 2.62× slower |
| largest 10 of 1,000 | `sorted(xs, reverse=True)[:k]` | 53.5 µs ±1%, baseline | 51.8 µs ±3%, baseline | 54.3 µs ±2%, baseline |
| largest 10 of 1,000 | `heapq.nlargest(k, xs)` | 19.6 µs ±1%, 2.74× faster | 15.6 µs ±2%, 3.31× faster | 19.4 µs ±2%, 2.81× faster |
| largest 10 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.01 ms ±1%, baseline | 987 µs ±2%, baseline | 1.02 ms ±2%, baseline |
| largest 10 of 10,000 | `heapq.nlargest(k, xs)` | 122 µs ±1%, 8.30× faster | 88.1 µs ±3%, 11.21× faster | 125 µs ±2%, 8.18× faster |
| largest 10 of 10,000 orders | `sorted(orders, key=..., reverse=True)[:k]` | 1.41 ms ±1%, baseline | 1.41 ms ±2%, baseline | 1.42 ms ±1%, baseline |
| largest 10 of 10,000 orders | `heapq.nlargest(k, orders, key=...)` | 358 µs ±1%, 3.95× faster | 273 µs ±6%, 5.14× faster | 359 µs ±2%, 3.97× faster |
| largest 1,000 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.02 ms ±0%, baseline | 979 µs ±2%, baseline | 1.04 ms ±6%, baseline |
| largest 1,000 of 10,000 | `heapq.nlargest(k, xs)` | 903 µs ±1%, 1.13× faster | 819 µs ±2%, 1.20× faster | 928 µs ±2%, 1.12× faster |
| largest 5,000 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.03 ms ±1%, baseline | 1.02 ms ±1%, baseline | 1.05 ms ±1%, baseline |
| largest 5,000 of 10,000 | `heapq.nlargest(k, xs)` | 2.57 ms ±4%, 2.50× slower | 2.45 ms ±3%, 2.42× slower | 2.59 ms ±1%, 2.48× slower |
| push and pop 2,000, largest first | `heappush(heap, -x)` | 353 µs ±1%, baseline | 328 µs ±1%, baseline | 409 µs ±2%, baseline |
| push and pop 2,000, largest first | `heappush_max(heap, x)` | 315 µs ±2%, 1.12× faster | 288 µs ±2%, 1.14× faster | 369 µs ±1%, 1.11× faster |

The numbers are in random order. Each run handles 10,000 of them, cut into different lists of the size that the case names: 100 lists of 100, 33 of 300 or 10 of 1,000.

## Sources

- [`heapq`](https://docs.python.org/3.15/library/heapq.html)
- [What's New in Python 3.14: `heapq`](https://docs.python.org/3.15/whatsnew/3.14.html#heapq)

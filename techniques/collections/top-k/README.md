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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| largest 10 of 100 | `sorted(xs, reverse=True)[:k]` | 546 µs ±6%, baseline | 539 µs ±1%, baseline | 547 µs ±1%, baseline |
| largest 10 of 100 | `heapq.nlargest(k, xs)` | 593 µs ±1%, 1.09× slower | 539 µs ±1%, within noise | 625 µs ±3%, 1.14× slower |
| largest 10 of 300 | `sorted(xs, reverse=True)[:k]` | 632 µs ±1%, baseline | 624 µs ±2%, baseline | 637 µs ±1%, baseline |
| largest 10 of 300 | `heapq.nlargest(k, xs)` | 323 µs ±8%, 1.96× faster | 284 µs ±1%, 2.20× faster | 329 µs ±5%, 1.93× faster |
| largest 10 of 1,000 | `sorted(xs, reverse=True)[:k]` | 767 µs ±1%, baseline | 772 µs ±1%, baseline | 777 µs ±2%, baseline |
| largest 10 of 1,000 | `heapq.nlargest(k, xs)` | 192 µs ±2%, 4.00× faster | 161 µs ±2%, 4.78× faster | 202 µs ±3%, 3.85× faster |
| largest 10 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.02 ms ±1%, baseline | 1 ms ±1%, baseline | 1.04 ms ±0%, baseline |
| largest 10 of 10,000 | `heapq.nlargest(k, xs)` | 122 µs ±1%, 8.34× faster | 90.8 µs ±3%, 11.07× faster | 127 µs ±1%, 8.17× faster |
| largest 10 of 10,000 orders | `sorted(orders, key=..., reverse=True)[:k]` | 1.4 ms ±1%, baseline | 1.45 ms ±4%, baseline | 1.45 ms ±1%, baseline |
| largest 10 of 10,000 orders | `heapq.nlargest(k, orders, key=...)` | 350 µs ±2%, 4.00× faster | 278 µs ±2%, 5.21× faster | 370 µs ±1%, 3.91× faster |
| largest 1,000 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.01 ms ±2%, baseline | 1.04 ms ±12%, baseline | 1.04 ms ±0%, baseline |
| largest 1,000 of 10,000 | `heapq.nlargest(k, xs)` | 875 µs ±2%, 1.15× faster | 853 µs ±1%, 1.22× faster | 943 µs ±0%, 1.11× faster |
| largest 5,000 of 10,000 | `sorted(xs, reverse=True)[:k]` | 1.02 ms ±8%, baseline | 1.02 ms ±1%, baseline | 1.05 ms ±1%, baseline |
| largest 5,000 of 10,000 | `heapq.nlargest(k, xs)` | 2.63 ms ±3%, 2.59× slower | 2.56 ms ±2%, 2.50× slower | 2.7 ms ±5%, 2.57× slower |
| push and pop 2,000, largest first | `heappush(heap, -x)` | 357 µs ±1%, baseline | 342 µs ±11%, baseline | 415 µs ±1%, baseline |
| push and pop 2,000, largest first | `heappush_max(heap, x)` | 318 µs ±1%, 1.12× faster | 294 µs ±1%, 1.16× faster | 370 µs ±1%, 1.12× faster |

The numbers are in random order. Each run handles 10,000 of them, cut into different lists of the size that the case names: 100 lists of 100, 33 of 300 or 10 of 1,000.

## Sources

- [`heapq`](https://docs.python.org/3.15/library/heapq.html)
- [What's New in Python 3.14: `heapq`](https://docs.python.org/3.15/whatsnew/3.14.html#heapq)

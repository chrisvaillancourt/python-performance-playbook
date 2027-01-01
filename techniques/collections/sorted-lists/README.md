# Search and extend sorted lists with `bisect`

In a sorted list of 10,000 numbers, `bisect_left` found positions @@ratio: find 10 positions / bisect_left(numbers, value)@@ faster than a Python loop. `list.index` was @@ratio: find 10 positions / numbers.index(value)@@ faster than the loop, but it still reads up to the match.

To keep a list sorted while adding to it, `insort` was @@ratio: add 100 numbers / insort()@@ faster than sorting after every `append`. If you can add everything first, sort once: @@ratio: add 100 numbers / extend(), then sort() once@@ faster.

`insort` finds the place quickly, but the insertion moves everything after it. `SortedList` from the package `sortedcontainers` keeps many short lists instead. Adding and removing was @@ratio: add 100, then remove them, 10,000 items / SortedList.add(), remove()@@ faster with 10,000 items, and @@ratio: add 100, then remove them, 1,000,000 items / SortedList.add(), remove()@@ faster with a million. Only the search takes longer than with `bisect_left`.

```python
from bisect import bisect_left, insort

position = bisect_left(times, start)  # first index with times[index] >= start
insort(events, event, key=lambda e: e.time)

events = SortedList(events, key=lambda e: e.time)  # for tens of thousands of items
events.add(event)
```

## Use it when

- You look up ranges or nearest values, such as price bands, version ranges or time windows.
- Items arrive one at a time and the list must be sorted in between.

## Don't use it when

- You only test whether a value is present. Use [a set](../membership/README.md).
- You add many items before the next lookup. Extend the list and sort it once.
- The list has tens of thousands of items or more and changes all the time. Use `SortedList`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| find 10 positions | `loop until x >= value` | 893 µs ±3%, baseline | 762 µs ±3%, baseline | 1.08 ms ±1%, baseline |
| find 10 positions | `numbers.index(value)` | 289 µs ±2%, 3.09× faster | 289 µs ±2%, 2.64× faster | 299 µs ±1%, 3.62× faster |
| find 10 positions | `bisect_left(numbers, value)` | 821 ns ±1%, 1087.43× faster | 813 ns ±2%, 937.08× faster | 1.05 µs ±1%, 1031.87× faster |
| add 100 numbers | `append() and sort() each time` | 2.94 ms ±2%, baseline | 3.13 ms ±2%, baseline | 3.09 ms ±1%, baseline |
| add 100 numbers | `insort()` | 96.1 µs ±2%, 30.64× faster | 97.2 µs ±2%, 32.21× faster | 145 µs ±1%, 21.30× faster |
| add 100 numbers | `extend(), then sort() once` | 59.6 µs ±2%, 49.40× faster | 63.6 µs ±1%, 49.19× faster | 68.2 µs ±3%, 45.30× faster |

## Sources

- [`bisect`](https://docs.python.org/3.15/library/bisect.html)
- [sortedcontainers](https://pypi.org/project/sortedcontainers/), version 2.4.0, which runs on both builds

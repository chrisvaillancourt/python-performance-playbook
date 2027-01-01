# Search and extend sorted lists with `bisect`

In a sorted list of 10,000 numbers, `bisect_left` found positions @@default: find 1,000 positions / bisect_left(numbers, value)@@ than a Python loop. `list.index` was @@default: find 1,000 positions / numbers.index(value)@@ than the loop, but it still reads up to the match.

To keep a list sorted while adding to it, `insort` was @@default: add 100 numbers / insort()@@ than sorting after every `append`. If you can add everything first, sort once: @@default: add 100 numbers / extend(), then sort() once@@.

`insort` finds the place quickly, but the insertion moves everything after it. `SortedList` from the package `sortedcontainers` keeps many short lists instead. Adding and removing was @@default: add 100, then remove them, 10,000 items / SortedList.add(), remove()@@ with 10,000 items, and @@default: add 100, then remove them, 1,000,000 items / SortedList.add(), remove()@@ with a million. But a search takes @@default: find 1,000 positions / SortedList.bisect_left(value), time divided by that of bisect_left(numbers, value)@@ times as long as with `bisect_left`.

```python
from bisect import bisect_left, insort

position = bisect_left(times, start)  # first index with times[index] >= start
insort(events, event, key=lambda e: e.time)

events = SortedList(events, key=lambda e: e.time)  # from sortedcontainers, for long lists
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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 7 of 33 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| find 10 positions | `loop until x >= value` | 943 µs ±1%, baseline | 812 µs ±1%, baseline | 1.09 ms ±1%, baseline |
| find 10 positions | `numbers.index(value)` | 310 µs ±3%, 3.04× faster | 304 µs ±3%, 2.67× faster | 328 µs ±22%, 3.32× faster |
| find 10 positions | `bisect_left(numbers, value)` | 885 ns ±2%, 1065.63× faster | 852 ns ±2%, 952.07× faster | 1.06 µs ±1%, 1031.32× faster |
| find 10 positions | `SortedList.bisect_left(value)` | 2.77 µs ±1%, 340.27× faster | 2.16 µs ±3%, 375.27× faster | 3.26 µs ±23%, 333.75× faster |
| add 100 numbers | `append() and sort() each time` | 3.18 ms ±1%, baseline | 3.19 ms ±2%, baseline | 3.21 ms ±3%, baseline |
| add 100 numbers | `insort()` | 101 µs ±1%, 31.54× faster | 105 µs ±14%, 30.52× faster | 149 µs ±2%, 21.61× faster |
| add 100 numbers | `extend(), then sort() once` | 64.5 µs ±1%, 49.34× faster | 65.2 µs ±4%, 48.94× faster | 71.1 µs ±3%, 45.22× faster |
| add 100, then remove them, 10,000 items | `insort(), del numbers[i]` | 165 µs ±2%, baseline | 167 µs ±10%, baseline | 326 µs ±32%, baseline |
| add 100, then remove them, 10,000 items | `SortedList.add(), remove()` | 116 µs ±21%, 1.43× faster | 83.8 µs ±2%, 1.99× faster | 136 µs ±1%, 2.41× faster |
| add 100, then remove them, 1,000,000 items | `insort(), del numbers[i]` | 27.1 ms ±5%, baseline | 27.5 ms ±7%, baseline | 35.5 ms ±11%, baseline |
| add 100, then remove them, 1,000,000 items | `SortedList.add(), remove()` | 174 µs ±2%, 156.04× faster | 133 µs ±5%, 206.94× faster | 227 µs ±11%, 156.20× faster |

The numbers to find and to add are different ones in each round, in random order.

## Sources

- [`bisect`](https://docs.python.org/3.15/library/bisect.html)
- [sortedcontainers](https://pypi.org/project/sortedcontainers/), version 2.4.0, which runs on both builds

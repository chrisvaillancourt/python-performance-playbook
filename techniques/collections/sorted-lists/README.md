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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 23 of 33 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| find 10 positions | `loop until x >= value` | 952 µs ±3%, baseline | 919 µs ±22%, baseline | 1.34 ms ±29%, baseline |
| find 10 positions | `numbers.index(value)` | 341 µs ±24%, 2.79× faster | 337 µs ±25%, 2.73× faster | 402 µs ±29%, 3.35× faster |
| find 10 positions | `bisect_left(numbers, value)` | 889 ns ±3%, 1071.08× faster | 991 ns ±24%, 926.62× faster | 1.22 µs ±23%, 1101.66× faster |
| find 10 positions | `SortedList.bisect_left(value)` | 3.93 µs ±32%, 242.44× faster | 2.34 µs ±18%, 391.82× faster | 3.25 µs ±25%, 412.88× faster |
| add 100 numbers | `append() and sort() each time` | 3.22 ms ±2%, baseline | 3.19 ms ±2%, baseline | 3.25 ms ±10%, baseline |
| add 100 numbers | `insort()` | 101 µs ±1%, 31.88× faster | 110 µs ±17%, 29.02× faster | 148 µs ±3%, 21.90× faster |
| add 100 numbers | `extend(), then sort() once` | 68.6 µs ±14%, 46.93× faster | 67.3 µs ±9%, 47.42× faster | 75.1 µs ±19%, 43.27× faster |
| add 100, then remove them, 10,000 items | `insort(), del numbers[i]` | 168 µs ±5%, baseline | 183 µs ±18%, baseline | 303 µs ±14%, baseline |
| add 100, then remove them, 10,000 items | `SortedList.add(), remove()` | 127 µs ±24%, 1.32× faster | 96.1 µs ±23%, 1.90× faster | 142 µs ±14%, 2.13× faster |
| add 100, then remove them, 1,000,000 items | `insort(), del numbers[i]` | 27.2 ms ±4%, baseline | 27.2 ms ±5%, baseline | 36.9 ms ±17%, baseline |
| add 100, then remove them, 1,000,000 items | `SortedList.add(), remove()` | 196 µs ±21%, 138.79× faster | 151 µs ±22%, 180.33× faster | 248 µs ±27%, 148.75× faster |

## Sources

- [`bisect`](https://docs.python.org/3.15/library/bisect.html)
- [sortedcontainers](https://pypi.org/project/sortedcontainers/), version 2.4.0, which runs on both builds

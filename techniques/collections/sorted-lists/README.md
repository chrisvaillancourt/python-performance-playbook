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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 20 of 33 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| find 1,000 positions | `loop until x >= value` | 102 ms ±3%, baseline | 101 ms ±25%, baseline | 123 ms ±13%, baseline |
| find 1,000 positions | `numbers.index(value)` | 34.6 ms ±14%, 2.95× faster | 45.6 ms ±39%, 2.22× faster | 43.2 ms ±39%, 2.84× faster |
| find 1,000 positions | `bisect_left(numbers, value)` | 182 µs ±4%, 560.41× faster | 184 µs ±18%, 550.34× faster | 221 µs ±15%, 554.37× faster |
| find 1,000 positions | `SortedList.bisect_left(value)` | 463 µs ±16%, 220.48× faster | 353 µs ±9%, 287.08× faster | 487 µs ±19%, 251.51× faster |
| add 100 numbers | `append() and sort() each time` | 3.25 ms ±2%, baseline | 3.5 ms ±19%, baseline | 3.21 ms ±2%, baseline |
| add 100 numbers | `insort()` | 115 µs ±6%, 28.26× faster | 117 µs ±9%, 29.83× faster | 182 µs ±22%, 17.64× faster |
| add 100 numbers | `extend(), then sort() once` | 71.3 µs ±2%, 45.56× faster | 72.4 µs ±7%, 48.43× faster | 81 µs ±15%, 39.59× faster |
| add 100, then remove them, 10,000 items | `insort(), del numbers[i]` | 185 µs ±4%, baseline | 188 µs ±11%, baseline | 331 µs ±19%, baseline |
| add 100, then remove them, 10,000 items | `SortedList.add(), remove()` | 122 µs ±5%, 1.52× faster | 109 µs ±31%, 1.73× faster | 147 µs ±1%, 2.25× faster |
| add 100, then remove them, 1,000,000 items | `insort(), del numbers[i]` | 32.6 ms ±10%, baseline | 33.6 ms ±19%, baseline | 38.6 ms ±8%, baseline |
| add 100, then remove them, 1,000,000 items | `SortedList.add(), remove()` | 332 µs ±21%, 98.28× faster | 299 µs ±30%, 112.50× faster | 422 µs ±22%, 91.33× faster |

The numbers to find and to add are different ones in each round, in random order.

## Sources

- [`bisect`](https://docs.python.org/3.15/library/bisect.html)
- [sortedcontainers](https://pypi.org/project/sortedcontainers/), version 2.4.0, which runs on both builds

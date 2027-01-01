# Search and extend sorted lists with `bisect`

In a sorted list of 10,000 numbers, `bisect_left` found positions about 570× faster than a Python loop. `list.index` was about 3× faster than the loop, but it still reads up to the match.

To keep a list sorted while adding to it, `insort` was 28.7× faster than sorting after every `append`. If you can add everything first, sort once: 45.9× faster.

`insort` finds the place quickly, but the insertion moves everything after it. `SortedList` from the package `sortedcontainers` keeps many short lists instead. Adding and removing was about 1.5× faster with 10,000 items, and about 100× faster with a million. But a search takes 2.4 to 2.5 times as long as with `bisect_left`.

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 5 of 33 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| find 1,000 positions | `loop until x >= value` | 102 ms ±2%, baseline | 87.8 ms ±15%, baseline | 118 ms ±1%, baseline |
| find 1,000 positions | `numbers.index(value)` | 33.8 ms ±3%, 3.03× faster | 32.2 ms ±4%, 2.73× faster | 32.9 ms ±1%, 3.58× faster |
| find 1,000 positions | `bisect_left(numbers, value)` | 178 µs ±1%, 573.04× faster | 173 µs ±5%, 507.80× faster | 204 µs ±8%, 576.01× faster |
| find 1,000 positions | `SortedList.bisect_left(value)` | 427 µs ±1%, 239.25× faster | 342 µs ±6%, 257.12× faster | 447 µs ±1%, 263.17× faster |
| add 100 numbers | `append() and sort() each time` | 3.21 ms ±1%, baseline | 3.26 ms ±3%, baseline | 3.24 ms ±3%, baseline |
| add 100 numbers | `insort()` | 112 µs ±1%, 28.69× faster | 112 µs ±1%, 29.02× faster | 158 µs ±1%, 20.50× faster |
| add 100 numbers | `extend(), then sort() once` | 70 µs ±1%, 45.93× faster | 71.1 µs ±5%, 45.91× faster | 76.4 µs ±3%, 42.35× faster |
| add 100, then remove them, 10,000 items | `insort(), del numbers[i]` | 181 µs ±1%, baseline | 188 µs ±14%, baseline | 310 µs ±4%, baseline |
| add 100, then remove them, 10,000 items | `SortedList.add(), remove()` | 123 µs ±12%, 1.48× faster | 97 µs ±8%, 1.94× faster | 146 µs ±1%, 2.12× faster |
| add 100, then remove them, 1,000,000 items | `insort(), del numbers[i]` | 29 ms ±4%, baseline | 27.9 ms ±7%, baseline | 37.8 ms ±19%, baseline |
| add 100, then remove them, 1,000,000 items | `SortedList.add(), remove()` | 257 µs ±5%, 112.60× faster | 217 µs ±6%, 128.45× faster | 342 µs ±15%, 110.46× faster |

The numbers to find and to add are different ones in each round, in random order.

## Sources

- [`bisect`](https://docs.python.org/3.15/library/bisect.html)
- [sortedcontainers](https://pypi.org/project/sortedcontainers/), version 2.4.0, which runs on both builds

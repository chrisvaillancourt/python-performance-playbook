# Use a `deque` when you take items from the front

`list.pop(0)` moves every remaining item. With 10,000 items waiting, a `deque` was @@ratio: 10,000 items waiting / deque, popleft()@@ faster. With 1,000 it was @@ratio: 1,000 items waiting / deque, popleft()@@ faster, and with ten it made no real difference.

```python
from collections import deque

queue = deque(jobs)
while queue:
    job = queue.popleft()
    queue.extend(job.children)

for job in jobs:  # the same, but keeps all jobs
    jobs.extend(job.children)

recent = deque(maxlen=100)  # keeps only the last 100 items
```

## Use it when

- Items leave at the front and should be freed: sliding windows, long-running work lists.

## Don't use it when

- You visit each item once and can keep them all, as in most breadth-first searches. A `for` loop also reaches items that are appended on the way, and was @@ratio: breadth-first search of 10,000 nodes / for node in nodes, which grows@@ faster than the `deque`.
- You only add and remove at the end. A list does that just as well.
- You read by index in the middle. `deque[i]` walks from the nearest end, and a deque can't be sliced.
- Threads wait for items to arrive. Use [`queue.SimpleQueue`](../../concurrency/simple-queue/README.md), which can block.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 9 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10 items waiting | `list, pop(0)` | 23.3 µs ±6%, baseline | 15.1 µs ±6%, baseline | 41.4 µs ±6%, baseline |
| 10 items waiting | `deque, popleft()` | 23 µs ±3%, within noise | 14.5 µs ±5%, within noise | 42.3 µs ±4%, within noise |
| 1,000 items waiting | `list, pop(0)` | 68.2 µs ±2%, baseline | 64.2 µs ±12%, baseline | 80.6 µs ±3%, baseline |
| 1,000 items waiting | `deque, popleft()` | 27.8 µs ±25%, 2.45× faster | 15.2 µs ±16%, 4.23× faster | 42.3 µs ±1%, 1.91× faster |
| 10,000 items waiting | `list, pop(0)` | 1.48 ms ±0%, baseline | 1.47 ms ±2%, baseline | 1.48 ms ±1%, baseline |
| 10,000 items waiting | `deque, popleft()` | 23 µs ±1%, 64.24× faster | 14.8 µs ±16%, 99.76× faster | 43.3 µs ±12%, 34.07× faster |
| breadth-first search of 10,000 nodes | `deque, popleft()` | 621 µs ±27%, baseline | 413 µs ±10%, baseline | 845 µs ±25%, baseline |
| breadth-first search of 10,000 nodes | `for node in nodes, which grows` | 334 µs ±18%, 1.86× faster | 241 µs ±12%, 1.71× faster | 508 µs ±2%, 1.66× faster |

With items waiting, each run adds 1,000 items at the end and removes 1,000 from the front.

## Sources

- [`collections.deque`](https://docs.python.org/3.15/library/collections.html#deque-objects)

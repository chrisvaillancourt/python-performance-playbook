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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10 items waiting | `list, pop(0)` | 22.4 µs ±2%, baseline | 14.7 µs ±1%, baseline | 39.9 µs ±4%, baseline |
| 10 items waiting | `deque, popleft()` | 21.5 µs ±2%, 1.04× faster | 13.5 µs ±1%, 1.09× faster | 41.5 µs ±3%, within noise |
| 1,000 items waiting | `list, pop(0)` | 63.4 µs ±2%, baseline | 56.1 µs ±1%, baseline | 76.5 µs ±2%, baseline |
| 1,000 items waiting | `deque, popleft()` | 21.6 µs ±3%, 2.94× faster | 13.8 µs ±2%, 4.08× faster | 40.4 µs ±3%, 1.90× faster |
| 10,000 items waiting | `list, pop(0)` | 1.47 ms ±0%, baseline | 1.46 ms ±0%, baseline | 1.47 ms ±0%, baseline |
| 10,000 items waiting | `deque, popleft()` | 21.5 µs ±1%, 68.41× faster | 13.8 µs ±2%, 106.29× faster | 40.5 µs ±5%, 36.36× faster |

With items waiting, each run adds 1,000 items at the end and removes 1,000 from the front.

## Sources

- [`collections.deque`](https://docs.python.org/3.15/library/collections.html#deque-objects)

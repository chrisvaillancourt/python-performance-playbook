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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 17 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10 items waiting | `list, pop(0)` | 23.1 µs ±2%, baseline | 19.6 µs ±26%, baseline | 45.6 µs ±15%, baseline |
| 10 items waiting | `deque, popleft()` | 26.1 µs ±24%, within noise | 18.8 µs ±29%, within noise | 42.8 µs ±7%, within noise |
| 1,000 items waiting | `list, pop(0)` | 72.5 µs ±17%, baseline | 79.8 µs ±20%, baseline | 80.2 µs ±1%, baseline |
| 1,000 items waiting | `deque, popleft()` | 26.6 µs ±20%, 2.73× faster | 17.3 µs ±27%, 4.61× faster | 42.6 µs ±6%, 1.88× faster |
| 10,000 items waiting | `list, pop(0)` | 1.5 ms ±3%, baseline | 1.47 ms ±4%, baseline | 1.49 ms ±5%, baseline |
| 10,000 items waiting | `deque, popleft()` | 30.2 µs ±24%, 49.60× faster | 17.4 µs ±26%, 84.55× faster | 49.7 µs ±16%, 30.10× faster |
| breadth-first search of 10,000 nodes | `deque, popleft()` | 623 µs ±20%, baseline | 591 µs ±32%, baseline | 716 µs ±21%, baseline |
| breadth-first search of 10,000 nodes | `for node in nodes, which grows` | 486 µs ±26%, within noise | 260 µs ±19%, 2.27× faster | 530 µs ±11%, within noise |

With items waiting, each run adds 1,000 items at the end and removes 1,000 from the front.

## Sources

- [`collections.deque`](https://docs.python.org/3.15/library/collections.html#deque-objects)

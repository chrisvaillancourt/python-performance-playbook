# Use `SimpleQueue` to pass items between threads

`queue.Queue` is written in Python and takes a lock and notifies a condition for every item. `queue.SimpleQueue` is written in C. It moved 10,000 items between two threads @@ratio: 10,000 items, "queue.SimpleQueue"@@ faster, in a test where the next item was nearly always there. When each thread waited for the other after every item, it was @@ratio or "within noise": questions and answers, "queue.SimpleQueue"@@, because waking a thread takes longer than either queue.

```python
from queue import SimpleQueue

jobs = SimpleQueue()
jobs.put(job)
job = jobs.get()  # waits; get(timeout=5) and get_nowait() work too
```

Batches help too, and they keep `maxsize`. With 100 items in each `put`, `queue.Queue` was @@ratio: 10,000 items, "queue.Queue, 100 items in each put"@@ faster than with single items.

## Use it when

- Threads exchange many small items, and the queue has no size limit.

## Don't use it when

- You need `maxsize`, `join()`, `task_done()` or `shutdown()`. `SimpleQueue` has none of them. Without a limit, a producer that is faster than its consumer fills the memory. Put batches into a `queue.Queue` instead.
- Items are few or slow to process, or the consumer usually waits for the next one. The difference is about @@time per item, default: 10,000 items, ("queue.Queue" − "queue.SimpleQueue") / 10,000@@, or @@the same, FT@@ on the free-threaded build.
- Only one thread is involved. Use [a `deque`](../../collections/queues/README.md).
- Both ends are coroutines. That is what `asyncio.Queue` is for.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| two threads | `queue.Queue` | 5.07 ms ±2%, baseline | 4.2 ms ±1%, baseline | 23.1 ms ±5%, baseline |
| two threads | `queue.SimpleQueue` | 616 µs ±2%, 8.23× faster | 534 µs ±2%, 7.87× faster | 2.07 ms ±4%, 11.16× faster |
| one thread | `queue.Queue` | 5.03 ms ±1%, baseline | 4.17 ms ±1%, baseline | 5.66 ms ±1%, baseline |
| one thread | `queue.SimpleQueue` | 455 µs ±1%, 11.05× faster | 439 µs ±3%, 9.51× faster | 645 µs ±1%, 8.77× faster |

## Sources

- [`queue.SimpleQueue`](https://docs.python.org/3.15/library/queue.html#queue.SimpleQueue)

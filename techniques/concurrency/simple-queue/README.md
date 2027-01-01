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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 21 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| two threads, 10,000 items | `queue.Queue` | 5.29 ms ±2%, baseline | 4.42 ms ±2%, baseline | 20 ms ±8%, baseline |
| two threads, 10,000 items | `queue.SimpleQueue` | 631 µs ±2%, 8.38× faster | 585 µs ±3%, 7.56× faster | 2.26 ms ±4%, 8.85× faster |
| two threads, 10,000 items | `queue.Queue, 100 items in each put` | 510 µs ±5%, 10.37× faster | 476 µs ±5%, 9.29× faster | 822 µs ±2%, 24.32× faster |
| two threads, 1,000 questions and answers | `queue.Queue` | 31.1 ms ±1%, baseline | 30.4 ms ±3%, baseline | 10.1 ms ±4%, baseline |
| two threads, 1,000 questions and answers | `queue.SimpleQueue` | 23.8 ms ±3%, 1.31× faster | 24.1 ms ±2%, 1.26× faster | 23.9 ms ±1%, 2.37× slower |
| one thread, 10,000 items | `queue.Queue` | 5.16 ms ±3%, baseline | 4.26 ms ±3%, baseline | 6.08 ms ±1%, baseline |
| one thread, 10,000 items | `queue.SimpleQueue` | 468 µs ±2%, 11.02× faster | 444 µs ±2%, 9.60× faster | 702 µs ±2%, 8.66× faster |

## Sources

- [`queue.SimpleQueue`](https://docs.python.org/3.15/library/queue.html#queue.SimpleQueue)

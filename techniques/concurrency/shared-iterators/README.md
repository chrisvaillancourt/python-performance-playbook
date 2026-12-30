# Share an iterator between threads with `serialize_iterator`, in batches

A generator raises `ValueError` when two threads advance it at the same time. Python 3.15 adds `threading.serialize_iterator()`, which puts a lock around any iterator. It is a convenience: it ran as fast as a hand-written class with a lock on the default build, and 1.16× slower on the free-threaded one. The speed comes from batches. Taking 200 items at a time was 2.41× faster than taking them one by one, and 4.65× faster on the free-threaded build.

```python
import threading
from itertools import batched

rows = threading.serialize_iterator(batched(read_rows(path), 200))


def worker():
    for batch in rows:  # each batch goes to exactly one thread
        for row in batch:
            handle(row)
```

`threading.concurrent_tee()` is the other new tool. It gives every thread all of the items, not a share of them.

## Use it when

- Several threads take work from one generator, file or cursor.

## Don't use it when

- All the items are in a list. Split the list, so that the threads share nothing.
- Each item takes milliseconds to process. The lock doesn't matter then, and small batches spread the work more evenly.
- The items come from other threads. Use [a queue](../simple-queue/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `iterator class with a lock` | 1.8 ms ±1% | baseline |
| default | `threading.serialize_iterator` | 1.84 ms ±3% | within noise |
| default | `serialize_iterator, batches of 200` | 747 µs ±3% | 2.41× faster |
| default + JIT | `iterator class with a lock` | 1.65 ms ±1% | baseline |
| default + JIT | `threading.serialize_iterator` | 1.66 ms ±1% | within noise |
| default + JIT | `serialize_iterator, batches of 200` | 761 µs ±1% | 2.17× faster |
| free-threaded | `iterator class with a lock` | 8.31 ms ±5% | baseline |
| free-threaded | `threading.serialize_iterator` | 9.64 ms ±5% | 1.16× slower |
| free-threaded | `serialize_iterator, batches of 200` | 1.79 ms ±1% | 4.65× faster |

## Sources

- [`threading.serialize_iterator`](https://docs.python.org/3.15/library/threading.html#threading.serialize_iterator)
- [What's New in Python 3.15: `threading`](https://docs.python.org/3.15/whatsnew/3.15.html#threading)

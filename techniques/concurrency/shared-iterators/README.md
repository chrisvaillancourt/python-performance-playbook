# Share an iterator between threads in batches

A generator raises `ValueError` when two threads advance it at the same time. A lock solves that, but costs more than a cheap item. Four threads that added up 20,000 numbers one by one took @@ratio, default: no work, "serialize_iterator"@@ as long as a single thread, and @@ratio, FT: no work, "serialize_iterator"@@ on the free-threaded build. In batches of 200 it was @@ratio, default: no work, "serialize_iterator over batches"@@ and @@ratio, FT: the same@@.

With @@time per item: 300 steps, default, "one thread, no lock" / 2,000@@ of work for each item, batches made four threads @@ratio, FT: 300 steps, "serialize_iterator over batches"@@ faster than one on the free-threaded build. On the default build they gain nothing unless the work waits or releases the GIL.

The simplest way is `map` with `buffersize=` (3.14), which was @@ratio, FT: 300 steps, "executor.map over batches"@@ faster than one thread there. The calling thread reads a few batches ahead, and gets the results and every error:

```python
with ThreadPoolExecutor(4) as pool:
    for result in pool.map(handle_batch, batched(read_rows(path), 200), buffersize=8):
        ...
```

If your threads fetch their work themselves, `threading.serialize_iterator()` (3.15) puts a lock around any iterator:

```python
batches = threading.serialize_iterator(batched(read_rows(path), 200))

for batch in batches:  # in every thread. Each batch goes to exactly one of them
    handle_batch(batch)
```

If `read_rows` fails, only one of these threads gets the error, and the others end as if they had seen all rows. Either way, `batched` drops the rows of the unfinished batch.

## Use it when

- Several threads take work from one generator, file or cursor, and the work on an item takes longer than producing it.

## Don't use it when

- All the items are in a list. Split the list.
- Each item takes milliseconds. Then small batches, or none, spread the work more evenly.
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
- [`Executor.map`](https://docs.python.org/3.15/library/concurrent.futures.html#concurrent.futures.Executor.map)
- [What's New in Python 3.15: `threading`](https://docs.python.org/3.15/whatsnew/3.15.html#threading)

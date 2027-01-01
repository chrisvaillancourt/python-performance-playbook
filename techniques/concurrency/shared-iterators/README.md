# Share an iterator between threads in batches

A generator raises `ValueError` when two threads advance it at the same time. A lock solves that, but costs more than a cheap item. Four threads that added up 20,000 numbers one by one took 3.6 to 4× as long as a single thread, and almost 10× on the free-threaded build. In batches of 200 it was still about 2× on both.

With about 5 µs of work for each item, batches made four threads 2.3 to 3.4× faster than one on the free-threaded build, and single items 2 to 2.3×. On the default build they gain nothing unless the work waits or releases the GIL.

The simplest way is `map` with `buffersize=` (3.14). The calling thread reads a few batches ahead, and gets the results up to the first error:

```python
with ThreadPoolExecutor(4) as pool:
    for result in pool.map(handle_batch, batched(read_rows(path), 200), buffersize=8):
        ...
```

`map` needs about 20 to 35 µs more for each batch than threads of your own. With the small batches of this test it was about 2× faster than one thread, so make each batch worth a millisecond or more. If your threads fetch their work themselves, `threading.serialize_iterator()` (3.15) puts a lock around any iterator:

```python
batches = threading.serialize_iterator(batched(read_rows(path), 200))

for batch in batches:  # in every thread. Each batch goes to exactly one of them
    handle_batch(batch)
```

If `read_rows` fails, `batched` drops the rows of the unfinished batch. `map` raises the error while it reads ahead, so you also lose the results of up to `buffersize` batches before it, even if they have been handled. With threads of your own, only one of them gets the error, and the others end as if they had seen all rows.

## Use it when

- Several threads take work from one generator, file or cursor, and the work on an item takes longer than producing it.

## Don't use it when

- All the items are in a list. Split the list.
- Each item takes milliseconds. Then small batches, or none, spread the work more evenly.
- The items come from other threads. Use [a queue](../simple-queue/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 30 timings varies by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 20,000 items, no work, batches of 200 | `one thread, no lock` | 728 µs ±1%, baseline | 748 µs ±9%, baseline | 1.06 ms ±2%, baseline |
| 20,000 items, no work, batches of 200 | `iterator class with a lock` | 2.61 ms ±1%, 3.58× slower | 2.23 ms ±2%, 2.98× slower | 8.95 ms ±8%, 8.42× slower |
| 20,000 items, no work, batches of 200 | `serialize_iterator` | 2.62 ms ±2%, 3.60× slower | 2.22 ms ±2%, 2.96× slower | 10.3 ms ±5%, 9.71× slower |
| 20,000 items, no work, batches of 200 | `serialize_iterator over batches` | 1.25 ms ±1%, 1.72× slower | 1.16 ms ±3%, 1.55× slower | 2.18 ms ±1%, 2.05× slower |
| 20,000 items, no work, batches of 200 | `executor.map over batches` | 4.18 ms ±1%, 5.74× slower | 3.95 ms ±2%, 5.28× slower | 3.95 ms ±12%, 3.71× slower |
| 2,000 items, about 5 µs of work, batches of 20 | `one thread, no lock` | 9.29 ms ±2%, baseline | 7.62 ms ±2%, baseline | 10.3 ms ±1%, baseline |
| 2,000 items, about 5 µs of work, batches of 20 | `iterator class with a lock` | 9.99 ms ±2%, 1.08× slower | 8.29 ms ±2%, 1.09× slower | 4.22 ms ±3%, 2.44× faster |
| 2,000 items, about 5 µs of work, batches of 20 | `serialize_iterator` | 9.97 ms ±2%, 1.07× slower | 8.54 ms ±1%, 1.12× slower | 4.52 ms ±3%, 2.28× faster |
| 2,000 items, about 5 µs of work, batches of 20 | `serialize_iterator over batches` | 9.93 ms ±1%, 1.07× slower | 8.57 ms ±1%, 1.12× slower | 3.01 ms ±1%, 3.42× faster |
| 2,000 items, about 5 µs of work, batches of 20 | `executor.map over batches` | 13.2 ms ±2%, 1.42× slower | 12 ms ±1%, 1.58× slower | 5.01 ms ±2%, 2.05× faster |

## Sources

- [`threading.serialize_iterator`](https://docs.python.org/3.15/library/threading.html#threading.serialize_iterator)
- [`Executor.map`](https://docs.python.org/3.15/library/concurrent.futures.html#concurrent.futures.Executor.map)
- [What's New in Python 3.15: `threading`](https://docs.python.org/3.15/whatsnew/3.15.html#threading)

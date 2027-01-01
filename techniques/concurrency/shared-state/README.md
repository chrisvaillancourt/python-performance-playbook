# Give each thread its own data, and combine at the end

On the free-threaded build, threads that touch the same objects can be slower than one thread. Four threads that took a lock for each step needed @@ratio, FT: count, "4 threads, lock for each step"@@ as long as one thread, and four threads appending to one list @@ratio, FT: append, "4 threads, one list"@@.

Counting in a local variable and adding the result once helps twice. One thread was @@ratio, FT: count, "1 thread, count locally and add once"@@ faster, because it took the lock only once. Four threads were @@count, FT: "1 thread, count locally and add once" / "4 threads, count locally and add once"@@ faster than that.

Even reading is not free. Reading attributes of the same ten objects from four threads took @@ratio, FT: read, "4 threads, the same objects"@@ as long as from one thread that had made them, because taking an object out of a list or an attribute changes its reference count. When each thread made its own copy, four threads were @@ratio, FT: read, "4 threads, each makes its copy"@@ faster than one.

Make the copy inside the thread that uses it. [Counting is cheaper](https://peps.python.org/pep-0703/#biased-reference-counting) for the thread that made an object. A single thread took @@ratio, FT: read, "1 thread, objects made by another"@@ as long to read objects from another thread as its own. Which objects are affected, and what to do when they can't be copied, is in [sharing objects](../sharing-objects/README.md).

```python
def count_words(lines):
    counts = Counter()  # made in this thread
    for line in lines:
        counts.update(line.split())
    return counts


with ThreadPoolExecutor(4) as pool:
    total = sum(pool.map(count_words, chunks), Counter())
```

## Use it when

- Threads run Python code in parallel on the free-threaded build. This matters more than any other change there.
- A lock is taken for each item. Take it once for each batch. This also helps a single thread, and the default build.

## Don't use it when

- The code runs only on the default build, and takes no locks. Threads take turns there, so they don't fight over an object.
- Threads only read, and the objects are safe to share. `None`, small integers and constants from the source code always are. Functions and classes are, unless they come out of a list or a dict. [Sharing objects](../sharing-objects/README.md) has the whole table.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| count steps | `1 thread, lock for each step` | 5.28 ms ±1%, baseline | 4.06 ms ±5%, baseline | 8.86 ms ±1%, baseline |
| count steps | `1 thread, count locally and add once` | 1.62 ms ±2%, 3.25× faster | 1.42 ms ±1%, 2.86× faster | 1.82 ms ±1%, 4.87× faster |
| count steps | `4 threads, lock for each step` | 5.47 ms ±2%, 1.04× slower | 4.37 ms ±1%, 1.08× slower | 20.4 ms ±5%, 2.30× slower |
| count steps | `4 threads, count locally and add once` | 1.83 ms ±2%, 2.88× faster | 1.68 ms ±2%, 2.41× faster | 776 µs ±1%, 11.42× faster |
| read 10 objects | `1 thread, objects it made` | 1.05 ms ±4%, baseline | 809 µs ±1%, baseline | 1.27 ms ±4%, baseline |
| read 10 objects | `1 thread, objects made by another` | 1.05 ms ±2%, within noise | 756 µs ±2%, 1.07× faster | 3.31 ms ±2%, 2.61× slower |
| read 10 objects | `4 threads, the same objects` | 1.34 ms ±1%, 1.27× slower | 960 µs ±3%, 1.19× slower | 17 ms ±2%, 13.44× slower |
| read 10 objects | `4 threads, copies made by another` | 1.34 ms ±2%, 1.27× slower | 977 µs ±2%, 1.21× slower | 1.85 ms ±2%, 1.46× slower |
| read 10 objects | `4 threads, each makes its copy` | 1.34 ms ±2%, 1.27× slower | 1 ms ±3%, 1.24× slower | 671 µs ±3%, 1.89× faster |
| append results | `1 thread` | 2.06 ms ±2%, baseline | 1.77 ms ±2%, baseline | 6.39 ms ±1%, baseline |
| append results | `4 threads, one list` | 2.3 ms ±2%, 1.11× slower | 2 ms ±4%, 1.13× slower | 9.49 ms ±5%, 1.48× slower |
| append results | `4 threads, a list for each` | 2.59 ms ±4%, 1.25× slower | 2.3 ms ±2%, 1.30× slower | 4.4 ms ±3%, 1.45× faster |

Each variant does 100,000 steps in total. The times include starting the threads.

## Sources

- [Free threading: known limitations](https://docs.python.org/3.15/howto/free-threading-python.html#known-limitations)
- [Thread safety guarantees](https://docs.python.org/3.15/builtins/threadsafety.html)
- [PEP 703: biased and deferred reference counting](https://peps.python.org/pep-0703/#reference-counting)

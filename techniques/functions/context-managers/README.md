# Write hot context managers as classes

`@contextmanager` creates a generator and a helper object for every `with` statement. A class with `__enter__` and `__exit__` was @@ratio: class with __enter__@@ faster for the same trivial context, and a plain `try`/`finally` @@ratio: try / finally@@.

```python
class Track:
    def __init__(self, stats):
        self.stats = stats

    def __enter__(self):
        self.stats.active += 1

    def __exit__(self, *error):
        self.stats.active -= 1
```

If the manager keeps no state for each use, create one instance and enter it many times. That was @@ratio: one instance of the class@@ faster than `@contextmanager`, because it saves the construction too.

## Use it when

- The `with` statement runs inside a hot loop, for each request or for each record: timing, tracing, locking, counting.

## Don't use it when

- The body does I/O or anything else that takes microseconds. The overhead of `@contextmanager` is about half a microsecond, and the generator form is easier to read and to get right.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 12 timings vary by more than 10%.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `@contextmanager` | 563 µs ±2% | baseline |
| default | `class with __enter__` | 151 µs ±2% | 3.73× faster |
| default | `one instance of the class` | 118 µs ±6% | 4.79× faster |
| default | `try / finally` | 69.5 µs ±2% | 8.11× faster |
| default + JIT | `@contextmanager` | 550 µs ±2% | baseline |
| default + JIT | `class with __enter__` | 135 µs ±2% | 4.06× faster |
| default + JIT | `one instance of the class` | 98.2 µs ±7% | 5.59× faster |
| default + JIT | `try / finally` | 62.9 µs ±2% | 8.73× faster |
| free-threaded | `@contextmanager` | 688 µs ±1% | baseline |
| free-threaded | `class with __enter__` | 184 µs ±4% | 3.74× faster |
| free-threaded | `one instance of the class` | 154 µs ±2% | 4.48× faster |
| free-threaded | `try / finally` | 101 µs ±1% | 6.83× faster |

Each run enters and leaves the context 1,000 times.

## Sources

- [`contextlib.contextmanager`](https://docs.python.org/3.15/library/contextlib.html#contextlib.contextmanager)
- [The `with` statement](https://docs.python.org/3.15/reference/compound_stmts.html#the-with-statement)

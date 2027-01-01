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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `@contextmanager` | 548 µs ±1% | baseline |
| default | `class with __enter__` | 148 µs ±2% | 3.70× faster |
| default | `try / finally` | 68.2 µs ±2% | 8.03× faster |
| default + JIT | `@contextmanager` | 529 µs ±2% | baseline |
| default + JIT | `class with __enter__` | 129 µs ±2% | 4.09× faster |
| default + JIT | `try / finally` | 60.9 µs ±3% | 8.70× faster |
| free-threaded | `@contextmanager` | 665 µs ±1% | baseline |
| free-threaded | `class with __enter__` | 177 µs ±1% | 3.76× faster |
| free-threaded | `try / finally` | 98.4 µs ±4% | 6.76× faster |

Each run enters and leaves the context 1,000 times.

## Sources

- [`contextlib.contextmanager`](https://docs.python.org/3.15/library/contextlib.html#contextlib.contextmanager)
- [The `with` statement](https://docs.python.org/3.15/reference/compound_stmts.html#the-with-statement)

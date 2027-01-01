# Use generators to save memory, and time only with millions of values

A generator expression saves memory: @@memory: sum of 100,000 / sum(...)@@ instead of @@memory: sum of 100,000 / sum([...])@@ for a `sum` over 100,000 values. Whether it saves time depends on the number of values:

- For ten, it was @@ratio: sum of 10 / sum(...)@@ slower than a list.
- For 100,000, the two took about the same time, and which one won depended on the build.
- For five million, it was @@ratio: sum of 5,000,000 / sum(...)@@ faster.

`str.join` was @@ratio: str.join of 100,000 / ",".join(...)@@ slower with a generator, and `list(... for ...)` @@ratio: make a list of 100,000 / list(...)@@ slower than a list comprehension.

```python
total = sum(row.price * row.count for row in read_rows(path))  # the file never sits in memory
squares = [x * x for x in xs]  # not list(x * x for x in xs)
text = ",".join([str(x) for x in xs])  # join builds a list anyway
```

`str.join` is a special case. It needs the length of all parts before it starts, so it turns a generator into a list first. The generator saves nothing there.

## Use it when

- The data is large or endless, and the consumer looks at one item at a time.
- The consumer may stop early.

## Don't use it when

- The whole result is needed as a list, or is passed to `str.join`.
- The code is hot and you only need a total. A plain loop, or the built-in on the collection itself, beats both. See [aggregation](../aggregation/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| sum | `sum([...])` | 2.56 ms ±2%, baseline | 2.45 ms ±2%, baseline | 2.72 ms ±2%, baseline |
| sum | `sum(...)` | 2.4 ms ±1%, 1.07× faster | 2.68 ms ±1%, 1.10× slower | 2.5 ms ±1%, 1.09× faster |
| str.join | `",".join([...])` | 5.09 ms ±1%, baseline | 4.76 ms ±2%, baseline | 5.18 ms ±3%, baseline |
| str.join | `",".join(...)` | 5.81 ms ±1%, 1.14× slower | 5.99 ms ±1%, 1.26× slower | 5.97 ms ±3%, 1.15× slower |
| make a list | `[...]` | 2.14 ms ±2%, baseline | 2.08 ms ±4%, baseline | 2.27 ms ±2%, baseline |
| make a list | `list(...)` | 2.81 ms ±2%, 1.31× slower | 2.59 ms ±2%, 1.24× slower | 3.01 ms ±2%, 1.32× slower |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| sum | `sum([...])` | 3.81 MiB | 3.81 MiB | 5.5 MiB |
| sum | `sum(...)` | 568 B | 568 B | 648 B |
| str.join | `",".join([...])` | 5.7 MiB | 5.7 MiB | 7.23 MiB |
| str.join | `",".join(...)` | 5.7 MiB | 5.7 MiB | 7.23 MiB |
| make a list | `[...]` | 3.81 MiB | 3.81 MiB | 5.5 MiB |
| make a list | `list(...)` | 3.81 MiB | 3.81 MiB | 5.5 MiB |

## Sources

- [Generator expressions](https://docs.python.org/3.15/reference/expressions.html#generator-expressions)
- [`PyUnicode_Join` in the CPython source](https://github.com/python/cpython/blob/3.15/Objects/unicodeobject.c)

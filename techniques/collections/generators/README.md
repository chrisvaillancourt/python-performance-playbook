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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| sum of 10 | `sum([...])` | 235 ns ±1%, baseline | 220 ns ±1%, baseline | 262 ns ±1%, baseline |
| sum of 10 | `sum(...)` | 324 ns ±1%, 1.38× slower | 376 ns ±1%, 1.71× slower | 396 ns ±1%, 1.51× slower |
| sum of 100,000 | `sum([...])` | 2.54 ms ±2%, baseline | 2.39 ms ±2%, baseline | 2.85 ms ±1%, baseline |
| sum of 100,000 | `sum(...)` | 2.36 ms ±2%, 1.08× faster | 3.15 ms ±27%, within noise | 2.64 ms ±1%, 1.08× faster |
| sum of 5,000,000 | `sum([...])` | 168 ms ±1%, baseline | 165 ms ±1%, baseline | 214 ms ±4%, baseline |
| sum of 5,000,000 | `sum(...)` | 120 ms ±1%, 1.39× faster | 136 ms ±1%, 1.22× faster | 132 ms ±2%, 1.62× faster |
| str.join of 100,000 | `",".join([...])` | 5.15 ms ±1%, baseline | 4.94 ms ±1%, baseline | 5.45 ms ±1%, baseline |
| str.join of 100,000 | `",".join(...)` | 5.94 ms ±1%, 1.15× slower | 6.16 ms ±1%, 1.25× slower | 6.41 ms ±2%, 1.18× slower |
| make a list of 100,000 | `[...]` | 2.11 ms ±1%, baseline | 2.06 ms ±1%, baseline | 2.38 ms ±1%, baseline |
| make a list of 100,000 | `list(...)` | 2.94 ms ±14%, 1.39× slower | 2.53 ms ±1%, 1.23× slower | 3.1 ms ±1%, 1.30× slower |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| sum of 10 | `sum([...])` | 320 B | 320 B | 384 B |
| sum of 10 | `sum(...)` | 472 B | 472 B | 504 B |
| sum of 100,000 | `sum([...])` | 3.81 MiB | 3.81 MiB | 5.5 MiB |
| sum of 100,000 | `sum(...)` | 568 B | 568 B | 648 B |
| sum of 5,000,000 | `sum([...])` | 194 MiB | 194 MiB | 303 MiB |
| sum of 5,000,000 | `sum(...)` | 568 B | 568 B | 648 B |
| str.join of 100,000 | `",".join([...])` | 5.7 MiB | 5.7 MiB | 7.23 MiB |
| str.join of 100,000 | `",".join(...)` | 5.7 MiB | 5.7 MiB | 7.23 MiB |
| make a list of 100,000 | `[...]` | 3.81 MiB | 3.81 MiB | 5.5 MiB |
| make a list of 100,000 | `list(...)` | 3.81 MiB | 3.81 MiB | 5.5 MiB |

## Sources

- [Generator expressions](https://docs.python.org/3.15/reference/expressions.html#generator-expressions)
- [`PyUnicode_Join` in the CPython source](https://github.com/python/cpython/blob/3.15/Objects/unicodeobject.c)

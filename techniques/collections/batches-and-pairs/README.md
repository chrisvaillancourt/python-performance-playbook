# Use `itertools.batched` and `pairwise` for chunks and neighbors

`batched` takes any iterable, so a generator or a file doesn't have to become a list first. With batches of 1,000 rows from a generator it was @@ratio: batches of 1,000 from a generator / batched(rows, n)@@ faster than making a list and slicing it. If you already have a list, slice it: there `batched` was @@ratio: batches of 1,000 from a list / batched(xs, n)@@ slower, because it asks an iterator for each item. With batches of 10 the two were about level.

`pairwise(xs)` was @@ratio: neighboring pairs / pairwise(xs)@@ faster than looking up `xs[i]` and `xs[i + 1]`. `map` with a function from `operator` gave @@ratio: neighboring pairs / map(operator.sub, xs[1:], xs)@@.

```python
from itertools import batched, pairwise

for batch in batched(read_rows(), 1000):  # tuples of up to 1,000 rows
    insert(batch)

gaps = [after - before for before, after in pairwise(times)]
gaps = list(map(operator.sub, times[1:], times))  # the same
```

`batched` needs Python 3.12 and `pairwise` 3.10. Since 3.13, `batched(..., strict=True)` raises an error if the last batch is short.

## Use it when

- You send rows to a database or an API in groups, and read them one by one.
- You compare each item with the next one.

## Don't use it when

- You already have a list. Slice it.
- You need the batches as lists. `batched` gives tuples, and `list(batch)` costs a copy.
- The batches are large slices of `bytes`. Slice [a `memoryview`](../../bytes/memoryview-slices/README.md), which copies nothing.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| batches of 10 from a list | `xs[i : i + n]` | 55.1 µs ±1%, baseline | 51.6 µs ±2%, baseline | 62.9 µs ±1%, baseline |
| batches of 10 from a list | `batched(xs, n)` | 58.1 µs ±1%, 1.05× slower | 52.2 µs ±6%, within noise | 57.6 µs ±1%, 1.09× faster |
| batches of 1,000 from a list | `xs[i : i + n]` | 14 µs ±1%, baseline | 13.8 µs ±1%, baseline | 18.2 µs ±2%, baseline |
| batches of 1,000 from a list | `batched(xs, n)` | 29.5 µs ±2%, 2.10× slower | 31.7 µs ±26%, 2.29× slower | 33.4 µs ±2%, 1.84× slower |
| batches of 1,000 from a generator | `xs = list(rows), then xs[i : i + n]` | 147 µs ±1%, baseline | 153 µs ±4%, baseline | 217 µs ±2%, baseline |
| batches of 1,000 from a generator | `batched(rows, n)` | 130 µs ±1%, 1.13× faster | 144 µs ±2%, 1.06× faster | 179 µs ±2%, 1.21× faster |
| neighboring pairs | `xs[i + 1] - xs[i]` | 337 µs ±2%, baseline | 281 µs ±2%, baseline | 435 µs ±1%, baseline |
| neighboring pairs | `zip(xs, xs[1:])` | 313 µs ±2%, 1.07× faster | 284 µs ±2%, within noise | 360 µs ±1%, 1.21× faster |
| neighboring pairs | `pairwise(xs)` | 260 µs ±1%, 1.29× faster | 246 µs ±9%, 1.15× faster | 345 µs ±2%, 1.26× faster |
| neighboring pairs | `map(operator.sub, xs[1:], xs)` | 241 µs ±2%, 1.40× faster | 249 µs ±3%, 1.13× faster | 284 µs ±18%, 1.53× faster |

## Sources

- [`itertools.batched`](https://docs.python.org/3.15/library/itertools.html#itertools.batched), [`itertools.pairwise`](https://docs.python.org/3.15/library/itertools.html#itertools.pairwise)

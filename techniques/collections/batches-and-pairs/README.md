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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 29 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| batches of 10 from a list | `xs[i : i + n]` | 71.3 µs ±28%, baseline | 63.5 µs ±29%, baseline | 71 µs ±21%, baseline |
| batches of 10 from a list | `batched(xs, n)` | 76.7 µs ±29%, within noise | 65 µs ±34%, within noise | 68.3 µs ±25%, within noise |
| batches of 1,000 from a list | `xs[i : i + n]` | 15.2 µs ±25%, baseline | 16.9 µs ±23%, baseline | 23.1 µs ±37%, baseline |
| batches of 1,000 from a list | `batched(xs, n)` | 39.4 µs ±24%, 2.58× slower | 45.3 µs ±29%, 2.69× slower | 37.5 µs ±17%, within noise |
| batches of 1,000 from a generator | `xs = list(rows), then xs[i : i + n]` | 209 µs ±25%, baseline | 205 µs ±28%, baseline | 263 µs ±25%, baseline |
| batches of 1,000 from a generator | `batched(rows, n)` | 140 µs ±16%, within noise | 187 µs ±28%, within noise | 191 µs ±8%, within noise |
| neighboring pairs | `xs[i + 1] - xs[i]` | 395 µs ±24%, baseline | 386 µs ±30%, baseline | 494 µs ±26%, baseline |
| neighboring pairs | `zip(xs, xs[1:])` | 471 µs ±22%, within noise | 335 µs ±18%, within noise | 455 µs ±39%, within noise |
| neighboring pairs | `pairwise(xs)` | 416 µs ±24%, within noise | 292 µs ±23%, within noise | 452 µs ±29%, within noise |
| neighboring pairs | `map(operator.sub, xs[1:], xs)` | 315 µs ±18%, within noise | 276 µs ±29%, within noise | 320 µs ±24%, within noise |

## Sources

- [`itertools.batched`](https://docs.python.org/3.15/library/itertools.html#itertools.batched), [`itertools.pairwise`](https://docs.python.org/3.15/library/itertools.html#itertools.pairwise)

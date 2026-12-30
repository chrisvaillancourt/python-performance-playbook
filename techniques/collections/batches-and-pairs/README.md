# Use `itertools.batched` and `pairwise` for chunks and neighbors

`pairwise(xs)` was 1.28× faster than looking up `xs[i]` and `xs[i + 1]`. `batched(xs, 10)` was no faster than slicing a list by index. Its advantage is that it takes any iterable, so a generator or a file doesn't have to become a list first.

```python
from itertools import batched, pairwise

for batch in batched(rows, 1000):  # tuples of up to 1,000 rows
    insert(batch)

gaps = [after - before for before, after in pairwise(times)]
```

`batched` needs Python 3.12 and `pairwise` 3.10. Since 3.13, `batched(..., strict=True)` raises an error if the last batch is short.

## Use it when

- You send rows to a database or an API in groups.
- You compare each item with the next one.

## Don't use it when

- You already have a list and code that slices it. There is nothing to gain.
- You need the batches as lists. `batched` gives tuples, and `list(batch)` costs a copy.
- The batches are large slices of `bytes`. Slice [a `memoryview`](../../bytes/memoryview-slices/README.md), which copies nothing.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| batches of 10 | `xs[i : i + 10]` | 56.6 µs ±1%, baseline | 53.1 µs ±1%, baseline | 64.5 µs ±1%, baseline |
| batches of 10 | `batched(xs, 10)` | 59.7 µs ±12%, within noise | 53.6 µs ±1%, within noise | 57.3 µs ±2%, 1.13× faster |
| neighboring pairs | `xs[i + 1] - xs[i]` | 345 µs ±1%, baseline | 283 µs ±1%, baseline | 439 µs ±1%, baseline |
| neighboring pairs | `zip(xs, xs[1:])` | 317 µs ±1%, 1.09× faster | 286 µs ±1%, within noise | 364 µs ±1%, 1.21× faster |
| neighboring pairs | `pairwise(xs)` | 269 µs ±1%, 1.28× faster | 239 µs ±3%, 1.19× faster | 350 µs ±0%, 1.25× faster |

## Sources

- [`itertools.batched`](https://docs.python.org/3.15/library/itertools.html#itertools.batched), [`itertools.pairwise`](https://docs.python.org/3.15/library/itertools.html#itertools.pairwise)

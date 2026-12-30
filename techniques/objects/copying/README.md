# Copy by hand instead of with `deepcopy`

`copy.deepcopy()` inspects every object it meets. When you know the shape of the data, a comprehension that copies exactly the mutable parts was 10.15× faster. When you don't, a pickle round trip was 3.19× faster than `deepcopy`.

```python
copied = [{**record, "tags": record["tags"].copy()} for record in records]

copied = pickle.loads(pickle.dumps(records))  # any shape, if everything can be pickled
```

The best copy is the one you don't make. If nobody changes the data, share it, or make it immutable with [`frozendict`](../../collections/frozendict/README.md) and tuples.

## Use it when

- A profile shows `deepcopy`, for example in code that hands out default settings or test fixtures.
- The structure is known and shallow.

## Don't use it when

- The same object appears twice in the data and must stay one object in the copy. The comprehension makes two. `deepcopy` and pickle keep it as one.
- The objects define `__deepcopy__`, or hold locks, files or functions made at run time, which pickle rejects.
- You consider a JSON round trip. It was only 1.21× faster than `deepcopy`, much less than pickle, and it turns tuples into lists and dict keys into strings.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `copy.deepcopy(records)` | 111 µs ±2% | baseline |
| default | `pickle round trip` | 34.7 µs ±2% | 3.19× faster |
| default | `json round trip` | 91.7 µs ±1% | 1.21× faster |
| default | `comprehension that knows the shape` | 10.9 µs ±3% | 10.15× faster |
| default + JIT | `copy.deepcopy(records)` | 113 µs ±1% | baseline |
| default + JIT | `pickle round trip` | 34.4 µs ±3% | 3.28× faster |
| default + JIT | `json round trip` | 91 µs ±2% | 1.24× faster |
| default + JIT | `comprehension that knows the shape` | 10.7 µs ±2% | 10.55× faster |
| free-threaded | `copy.deepcopy(records)` | 121 µs ±1% | baseline |
| free-threaded | `pickle round trip` | 40.4 µs ±1% | 2.99× faster |
| free-threaded | `json round trip` | 104 µs ±1% | 1.16× faster |
| free-threaded | `comprehension that knows the shape` | 14.8 µs ±2% | 8.16× faster |

Each run copies 100 records with five fields, one of which is a list.

## Sources

- [`copy`](https://docs.python.org/3.15/library/copy.html)
- [`pickle`: what can be pickled](https://docs.python.org/3.15/library/pickle.html#what-can-be-pickled-and-unpickled)

# Copy by hand instead of with `deepcopy`

`copy.deepcopy()` inspects every object it meets. When you know the shape of the data, a comprehension that copies exactly the mutable parts was @@ratio: 100 records, by hand@@ faster.

When you don't, the package `copium` has a `deepcopy` in C that you call the same way. It was @@ratio: 100 records, copium.deepcopy@@ faster for records and @@ratio: 100 dataclass instances, copium.deepcopy@@ for instances of a class. It is young, at version 0.1, so run your tests with it.

With the standard library alone, a pickle round trip was @@ratio: 100 records, pickle@@ faster for the records and @@ratio: one small settings dict, pickle@@ for a small settings dict. But it copies every string, and `deepcopy` doesn't. For records with 20 kB of text it was @@ratio: 100 records with 20 kB of text, pickle@@.

```python
copied = [{**record, "tags": record["tags"].copy()} for record in records]

copied = copium.deepcopy(records)  # any shape
copied = pickle.loads(pickle.dumps(records))  # any shape without long strings
```

The best copy is the one you don't make. If nobody changes the data, share it, or make it immutable with [`frozendict`](../../collections/frozendict/README.md) and tuples.

## Use it when

- A profile shows `deepcopy`, for example in code that hands out default settings or test fixtures.
- The structure is known and shallow.

## Don't use it when

- The same object appears twice in the data and must stay one object in the copy. The comprehension makes two. The other ways keep it as one.
- You would use pickle and the objects define `__deepcopy__`, or hold functions made at run time, which pickle rejects.
- You consider a JSON round trip. It turns tuples into lists and dict keys into strings.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 100 records | `copy.deepcopy` | 114 µs ±1%, baseline | 120 µs ±4%, baseline | 125 µs ±2%, baseline |
| 100 records | `by hand` | 12.3 µs ±3%, 9.31× faster | 12.2 µs ±2%, 9.87× faster | 16.3 µs ±2%, 7.69× faster |
| 100 records | `copium.deepcopy` | 11.6 µs ±2%, 9.87× faster | 11.3 µs ±2%, 10.58× faster | 27.5 µs ±1%, 4.55× faster |
| 100 records | `pickle round trip` | 42.1 µs ±1%, 2.72× faster | 42.2 µs ±2%, 2.85× faster | 49.4 µs ±1%, 2.54× faster |
| 100 records with 20 kB of text | `copy.deepcopy` | 104 µs ±18%, baseline | 101 µs ±1%, baseline | 108 µs ±1%, baseline |
| 100 records with 20 kB of text | `by hand` | 12 µs ±2%, 8.67× faster | 11.9 µs ±2%, 8.52× faster | 16.3 µs ±1%, 6.61× faster |
| 100 records with 20 kB of text | `copium.deepcopy` | 9.43 µs ±2%, 11.01× faster | 9.36 µs ±2%, 10.82× faster | 21.3 µs ±1%, 5.07× faster |
| 100 records with 20 kB of text | `pickle round trip` | 724 µs ±6%, 6.98× slower | 700 µs ±3%, 6.92× slower | 692 µs ±8%, 6.41× slower |
| 100 dataclass instances | `copy.deepcopy` | 230 µs ±1%, baseline | 232 µs ±1%, baseline | 249 µs ±1%, baseline |
| 100 dataclass instances | `by hand` | 9.56 µs ±1%, 24.08× faster | 9.65 µs ±20%, 23.99× faster | 13.4 µs ±1%, 18.57× faster |
| 100 dataclass instances | `copium.deepcopy` | 46.9 µs ±1%, 4.91× faster | 47.1 µs ±1%, 4.91× faster | 64.2 µs ±1%, 3.88× faster |
| 100 dataclass instances | `pickle round trip` | 86.7 µs ±1%, 2.66× faster | 86.9 µs ±2%, 2.67× faster | 102 µs ±1%, 2.44× faster |
| one small settings dict | `copy.deepcopy` | 2.63 µs ±1%, baseline | 2.7 µs ±1%, baseline | 2.81 µs ±1%, baseline |
| one small settings dict | `by hand` | 283 ns ±1%, 9.30× faster | 298 ns ±3%, 9.04× faster | 408 ns ±5%, 6.89× faster |
| one small settings dict | `copium.deepcopy` | 260 ns ±1%, 10.11× faster | 253 ns ±1%, 10.66× faster | 544 ns ±2%, 5.17× faster |
| one small settings dict | `pickle round trip` | 1.54 µs ±1%, 1.71× faster | 1.54 µs ±3%, 1.75× faster | 1.63 µs ±1%, 1.73× faster |

Each run copies the data once. A record has five fields, or three with the long text, and one of them is a list.

## Sources

- [`copy`](https://docs.python.org/3.15/library/copy.html)
- [`pickle`: what can be pickled](https://docs.python.org/3.15/library/pickle.html#what-can-be-pickled-and-unpickled)
- [copium](https://github.com/Bobronium/copium)

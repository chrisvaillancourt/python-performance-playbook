# Group with `defaultdict`, count with `Counter`

For grouping, `defaultdict(list)` was @@ratio: group, 40 records for each key / defaultdict(list)@@ faster than `dict.setdefault`, which builds an empty list for every record and throws most of them away. That was with 40 records for each key. With two it gained nothing. Sorting first and using `itertools.groupby` was @@ratio: group, 40 records for each key / sorted() and itertools.groupby@@ slower than `setdefault`.

For counting, `Counter(names)` was @@ratio: count 10,000 names / Counter(names)@@ faster than counting by hand, because its loop runs in C. Give it the data without a generator expression: `Counter(row[0] for row in rows)` was no faster than the loop, and `Counter(map(itemgetter(0), rows))` @@ratio: count a field of 10,000 records / Counter(map(itemgetter(0), rows))@@ faster. `defaultdict(int)` gained nothing over `counts.get(name, 0) + 1`.

```python
groups = defaultdict(list)
for name, value in pairs:
    groups[name].append(value)

counts = Counter(names)
counts = Counter(map(itemgetter("country"), orders))  # count a field
top = counts.most_common(10)
```

## Use it when

- You collect values by key in one pass.
- You count things. `Counter` also adds, subtracts and combines counts.

## Don't use it when

- You count only a few items at a time. For ten names, `Counter` was @@ratio: count 10 names / Counter(names)@@ slower than a dict.
- You add to a `Counter` one key at a time in a Python loop, as in `counts[name] += 1`. Only `Counter(iterable)` and `counts.update(iterable)` use the fast loop.
- The records already arrive in order of the key. Then `groupby` needs no sort, and it holds only one group in memory.
- You hand a `defaultdict` to other code that looks up missing keys. `d[key]` creates the entry. Use `d.get(key)`, or pass on `dict(d)`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| group, 40 records for each key | `setdefault(key, []).append()` | 428 µs ±3%, baseline | 367 µs ±2%, baseline | 594 µs ±1%, baseline |
| group, 40 records for each key | `defaultdict(list)` | 291 µs ±1%, 1.47× faster | 300 µs ±12%, 1.22× faster | 415 µs ±1%, 1.43× faster |
| group, 40 records for each key | `sorted() and itertools.groupby` | 1.49 ms ±1%, 3.49× slower | 1.46 ms ±1%, 3.98× slower | 1.44 ms ±1%, 2.43× slower |
| group, 2 records for each key | `setdefault(key, []).append()` | 707 µs ±4%, baseline | 645 µs ±2%, baseline | 710 µs ±1%, baseline |
| group, 2 records for each key | `defaultdict(list)` | 698 µs ±2%, within noise | 696 µs ±2%, 1.08× slower | 706 µs ±1%, within noise |
| group, 2 records for each key | `sorted() and itertools.groupby` | 2.71 ms ±3%, 3.83× slower | 2.59 ms ±3%, 4.01× slower | 2.63 ms ±1%, 3.71× slower |
| count 10,000 names | `counts.get(key, 0) + 1` | 356 µs ±1%, baseline | 291 µs ±1%, baseline | 447 µs ±1%, baseline |
| count 10,000 names | `defaultdict(int)` | 363 µs ±19%, within noise | 411 µs ±2%, 1.41× slower | 444 µs ±2%, within noise |
| count 10,000 names | `Counter(names)` | 241 µs ±8%, 1.48× faster | 236 µs ±1%, 1.23× faster | 325 µs ±3%, 1.37× faster |
| count 10 names | `counts.get(key, 0) + 1` | 360 ns ±2%, baseline | 295 ns ±2%, baseline | 450 ns ±3%, baseline |
| count 10 names | `Counter(names)` | 596 ns ±2%, 1.66× slower | 599 ns ±3%, 2.03× slower | 749 ns ±2%, 1.66× slower |
| count a field of 10,000 records | `counts.get(key, 0) + 1` | 393 µs ±2%, baseline | 319 µs ±2%, baseline | 499 µs ±7%, baseline |
| count a field of 10,000 records | `Counter(row[0] for row in rows)` | 391 µs ±2%, within noise | 403 µs ±2%, 1.26× slower | 536 µs ±1%, within noise |
| count a field of 10,000 records | `Counter(map(itemgetter(0), rows))` | 307 µs ±2%, 1.28× faster | 303 µs ±2%, 1.05× faster | 403 µs ±2%, 1.24× faster |

There are 10,000 records and 250 different keys, or 5,000 keys with two records each.

## Sources

- [`collections.Counter`](https://docs.python.org/3.15/library/collections.html#collections.Counter), [`collections.defaultdict`](https://docs.python.org/3.15/library/collections.html#collections.defaultdict)
- [`dict.setdefault`](https://docs.python.org/3.15/builtins/stdtypes.html#dict.setdefault)

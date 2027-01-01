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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| group | `setdefault(key, []).append()` | 404 µs ±2%, baseline | 354 µs ±4%, baseline | 576 µs ±2%, baseline |
| group | `defaultdict(list)` | 272 µs ±2%, 1.48× faster | 278 µs ±2%, 1.27× faster | 398 µs ±2%, 1.45× faster |
| group | `sorted() and itertools.groupby` | 1.38 ms ±2%, 3.42× slower | 1.4 ms ±3%, 3.94× slower | 1.4 ms ±2%, 2.43× slower |
| count | `counts.get(key, 0) + 1` | 350 µs ±3%, baseline | 273 µs ±2%, baseline | 431 µs ±2%, baseline |
| count | `defaultdict(int)` | 346 µs ±10%, within noise | 400 µs ±2%, 1.46× slower | 426 µs ±3%, within noise |
| count | `Counter(names)` | 227 µs ±3%, 1.54× faster | 229 µs ±3%, 1.19× faster | 324 µs ±2%, 1.33× faster |

There are 10,000 records and 250 different keys, or 5,000 keys with two records each.

## Sources

- [`collections.Counter`](https://docs.python.org/3.15/library/collections.html#collections.Counter), [`collections.defaultdict`](https://docs.python.org/3.15/library/collections.html#collections.defaultdict)
- [`dict.setdefault`](https://docs.python.org/3.15/builtins/stdtypes.html#dict.setdefault)

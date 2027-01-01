# Flatten lists with `[*xs for xs in lists]`

Python 3.15 allows unpacking inside a comprehension. It is the shortest way to join a list of lists, and on the default build also the fastest: 1.88× faster than the nested comprehension for 1,000 lists of 3 items, and 6.06× faster for 100 lists of 100 items. For lists with a single item it gained next to nothing. On the free-threaded build it was 3.90× faster for the long lists, level for lists of 3, and 1.57× slower for lists with a single item.

```python
flat = [*xs for xs in lists]  # list
seen = {*xs for xs in lists}  # set
merged = {**d for d in dicts}  # dict, later values win
```

Without the new syntax, `out.extend(xs)` in a loop is the best choice. On 3.15 it was 1.42× faster than the nested comprehension for lists of 3 and 5.86× for lists of 100, but 1.33× slower for lists with a single item. On 3.14, where the nested comprehension takes longer, it won there too: 1.3× faster for lists with a single item, 1.7× for lists of 3 and 5.8× for lists of 100 (see [older_python.py](older_python.py)).

The usual recommendation, `list(chain.from_iterable(lists))`, gained next to nothing for lists of 3 and 1.57× for the long ones. On the free-threaded build it was always slower than the nested comprehension.

## Use it when

- You join sublists as they are.

## Don't use it when

- You filter or change the items. The nested form does that in the same pass: `[f(x) for xs in lists for x in xs if x]`.
- You only loop over the items once. Nest two `for` loops. `chain.from_iterable(lists)`, which is often recommended for this, was 1.42× slower. Use it if another function needs one iterator.
- The code must run on Python 3.14 or older, where this is a syntax error.

Don't reach for `sum(lists, [])`. It copies the result again for each sublist, so its time grows with the square of the length.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10,000 lists of 1 | `[x for xs in lists for x in xs]` | 123 µs ±1%, baseline | 124 µs ±1%, baseline | 194 µs ±0%, baseline |
| 10,000 lists of 1 | `list(chain.from_iterable(lists))` | 169 µs ±3%, 1.37× slower | 169 µs ±5%, 1.37× slower | 245 µs ±2%, 1.26× slower |
| 10,000 lists of 1 | `out.extend(xs) in a loop` | 164 µs ±1%, 1.33× slower | 122 µs ±1%, within noise | 350 µs ±2%, 1.80× slower |
| 10,000 lists of 1 | `[*xs for xs in lists]` | 119 µs ±2%, 1.03× faster | 99.5 µs ±1%, 1.25× faster | 304 µs ±1%, 1.57× slower |
| 1,000 lists of 3 | `[x for xs in lists for x in xs]` | 25.6 µs ±1%, baseline | 18.2 µs ±1%, baseline | 34.6 µs ±1%, baseline |
| 1,000 lists of 3 | `list(chain.from_iterable(lists))` | 24.7 µs ±2%, 1.03× faster | 24.7 µs ±1%, 1.36× slower | 50.6 µs ±1%, 1.46× slower |
| 1,000 lists of 3 | `out.extend(xs) in a loop` | 18 µs ±0%, 1.42× faster | 14.1 µs ±1%, 1.29× faster | 37.1 µs ±1%, 1.07× slower |
| 1,000 lists of 3 | `[*xs for xs in lists]` | 13.6 µs ±1%, 1.88× faster | 12.3 µs ±1%, 1.49× faster | 33.1 µs ±1%, 1.04× faster |
| 100 lists of 100 | `[x for xs in lists for x in xs]` | 57.4 µs ±0%, baseline | 38.6 µs ±1%, baseline | 87.8 µs ±2%, baseline |
| 100 lists of 100 | `list(chain.from_iterable(lists))` | 36.7 µs ±2%, 1.57× faster | 36.7 µs ±2%, 1.05× faster | 141 µs ±1%, 1.61× slower |
| 100 lists of 100 | `out.extend(xs) in a loop` | 9.79 µs ±1%, 5.86× faster | 9.38 µs ±1%, 4.12× faster | 22.9 µs ±1%, 3.83× faster |
| 100 lists of 100 | `[*xs for xs in lists]` | 9.48 µs ±1%, 6.06× faster | 9.27 µs ±0%, 4.17× faster | 22.5 µs ±1%, 3.90× faster |
| only add up 1,000 lists of 3 | `for xs in lists: for x in xs` | 35.9 µs ±1%, baseline | 25 µs ±4%, baseline | 44.6 µs ±1%, baseline |
| only add up 1,000 lists of 3 | `for x in chain.from_iterable(lists)` | 50.9 µs ±1%, 1.42× slower | 40.3 µs ±1%, 1.61× slower | 71 µs ±2%, 1.59× slower |
| only add up 1,000 lists of 3 | `for x in [*xs for xs in lists]` | 42 µs ±1%, 1.17× slower | 31.5 µs ±1%, 1.26× slower | 67.6 µs ±1%, 1.51× slower |

## Sources

- [PEP 798, Unpacking in Comprehensions](https://peps.python.org/pep-0798/)
- [What's New in Python 3.15](https://docs.python.org/3.15/whatsnew/3.15.html#whatsnew315-unpacking-in-comprehensions)

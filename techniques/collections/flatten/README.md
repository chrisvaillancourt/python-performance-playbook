# Flatten lists with `[*xs for xs in lists]`

Python 3.15 allows unpacking inside a comprehension. It is the shortest way to join a list of lists, and also the fastest: @@ratio: 1,000 lists of 3 / [*xs for xs in lists]@@ faster than the nested comprehension for 1,000 lists of 3 items, and @@ratio: 100 lists of 100 / [*xs for xs in lists]@@ faster for 100 lists of 100 items. For lists with a single item it gained next to nothing.

```python
flat = [*xs for xs in lists]  # list
seen = {*xs for xs in lists}  # set
merged = {**d for d in dicts}  # dict, later values win
```

Before 3.15, `out.extend(xs)` in a loop is the best choice. It was nearly as fast here (@@ratio: 1,000 lists of 3 / out.extend(xs) in a loop@@ and @@ratio: 100 lists of 100 / out.extend(xs) in a loop@@). Only for lists with a single item was it @@ratio: 10,000 lists of 1 / out.extend(xs) in a loop@@ slower than the nested comprehension. The usual recommendation, `list(chain.from_iterable(lists))`, gained nothing for short lists, @@ratio: 100 lists of 100 / list(chain.from_iterable(lists))@@ for long ones, and was slower than the nested comprehension on the free-threaded build.

## Use it when

- You join sublists as they are.

## Don't use it when

- You filter or change the items. The nested form does that in the same pass: `[f(x) for xs in lists for x in xs if x]`.
- You only loop over the items once. Nest two `for` loops. `chain.from_iterable(lists)`, which is often recommended for this, was @@ratio: only add up 1,000 lists of 3 / for x in chain.from_iterable(lists)@@ slower. Use it if another function needs one iterator.
- The code must run on Python 3.14 or older, where this is a syntax error.

Don't reach for `sum(lists, [])`. It copies the result again for each sublist, so its time grows with the square of the length.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 lists of 3 | `[x for xs in lists for x in xs]` | 26 µs ±1%, baseline | 18.6 µs ±1%, baseline | 36.5 µs ±12%, baseline |
| 1,000 lists of 3 | `list(chain.from_iterable(lists))` | 25.6 µs ±3%, within noise | 25.2 µs ±2%, 1.36× slower | 51.4 µs ±1%, 1.41× slower |
| 1,000 lists of 3 | `out.extend(xs) in a loop` | 18.5 µs ±1%, 1.41× faster | 14.4 µs ±1%, 1.29× faster | 38 µs ±1%, within noise |
| 1,000 lists of 3 | `[*xs for xs in lists]` | 14 µs ±1%, 1.86× faster | 12.6 µs ±1%, 1.48× faster | 33.5 µs ±1%, within noise |
| 100 lists of 100 | `[x for xs in lists for x in xs]` | 58.9 µs ±1%, baseline | 39.4 µs ±0%, baseline | 89 µs ±1%, baseline |
| 100 lists of 100 | `list(chain.from_iterable(lists))` | 37.3 µs ±1%, 1.58× faster | 37.5 µs ±1%, 1.05× faster | 144 µs ±1%, 1.61× slower |
| 100 lists of 100 | `out.extend(xs) in a loop` | 10 µs ±1%, 5.89× faster | 10.4 µs ±4%, 3.80× faster | 23.5 µs ±1%, 3.79× faster |
| 100 lists of 100 | `[*xs for xs in lists]` | 9.59 µs ±1%, 6.14× faster | 10.1 µs ±0%, 3.89× faster | 23 µs ±1%, 3.88× faster |

## Sources

- [PEP 798, Unpacking in Comprehensions](https://peps.python.org/pep-0798/)
- [What's New in Python 3.15](https://docs.python.org/3.15/whatsnew/3.15.html#whatsnew315-unpacking-in-comprehensions)

# Let set operators do the loop

`a & b` was @@ratio: members in both sets / a & b@@ faster than a set comprehension. `isdisjoint` was @@ratio: any overlap, when there is none / not b.isdisjoint(a)@@ faster than a loop.

The views of a dict support the same operators, but `old.keys() - new.keys()` goes through all of `new`. With 10,000 keys on both sides it was @@ratio: missing keys, half of 10,000 / old.keys() - new.keys()@@ faster than a comprehension if half of them were missing, and level if only 1% were. With 10 keys against 100,000 it was @@ratio: missing keys, 5 of 10, new has 100,000 / old.keys() - new.keys()@@ slower.

```python
common = allowed & requested
if not blocked.isdisjoint(tags):  # True if at least one tag is blocked
    reject()
removed = {k for k in old if k not in new}  # goes through `old` only
changed = {k: v for k, v in new.items() if k not in old or old[k] != v}
```

`dict(new.items() - old.items())` is shorter than the last line, but was @@ratio: changed items, 1% of 10,000 / dict(new.items() - old.items())@@ slower, and fails if a value can't be hashed.

## Use it when

- You compare two sets, such as permissions or tags, or the keys of two dicts of about the same size.

## Don't use it when

- You need the order of the original. Sets don't keep it.
- One side is a short list and the other a large set. `[x for x in few if x in many]` touches only the few items, while `set(few) & many` first builds a set. `many.intersection(few)` takes any iterable.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 16 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| members in both sets | `{x for x in a if x in b}` | 589 µs ±17%, baseline | 552 µs ±13%, baseline | 659 µs ±13%, baseline |
| members in both sets | `a & b` | 384 µs ±10%, 1.53× faster | 366 µs ±6%, 1.51× faster | 380 µs ±7%, 1.74× faster |
| any overlap, when there is none | `loop with return` | 80.4 µs ±30%, baseline | 51.2 µs ±15%, baseline | 82 µs ±2%, baseline |
| any overlap, when there is none | `not b.isdisjoint(a)` | 40.7 µs ±18%, 1.97× faster | 37.6 µs ±10%, 1.36× faster | 37.3 µs ±3%, 2.20× faster |
| missing keys, half of 10,000 | `{k for k in old if k not in new}` | 443 µs ±15%, baseline | 368 µs ±2%, baseline | 514 µs ±8%, baseline |
| missing keys, half of 10,000 | `old.keys() - new.keys()` | 373 µs ±29%, within noise | 349 µs ±10%, within noise | 391 µs ±11%, 1.32× faster |
| missing keys, 1% of 10,000 | `{k for k in old if k not in new}` | 247 µs ±11%, baseline | 197 µs ±2%, baseline | 273 µs ±1%, baseline |
| missing keys, 1% of 10,000 | `old.keys() - new.keys()` | 281 µs ±2%, 1.14× slower | 290 µs ±13%, 1.47× slower | 328 µs ±5%, 1.20× slower |
| missing keys, 5 of 10, new has 100,000 | `{k for k in old if k not in new}` | 304 ns ±23%, baseline | 271 ns ±24%, baseline | 313 ns ±2%, baseline |
| missing keys, 5 of 10, new has 100,000 | `old.keys() - new.keys()` | 1.26 ms ±9%, 4137.16× slower | 1.26 ms ±11%, 4636.17× slower | 1.54 ms ±4%, 4921.98× slower |
| changed items, 1% of 10,000 | `{k: v for k, v in new.items() if ...}` | 474 µs ±5%, baseline | 334 µs ±3%, baseline | 533 µs ±2%, baseline |
| changed items, 1% of 10,000 | `dict(new.items() - old.items())` | 897 µs ±25%, 1.89× slower | 789 µs ±2%, 2.36× slower | 910 µs ±2%, 1.71× slower |

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [Dictionary view objects](https://docs.python.org/3.15/builtins/stdtypes.html#dictionary-view-objects)
- [`dictviews_sub` in the CPython source](https://github.com/python/cpython/blob/3.15/Objects/dictobject.c)

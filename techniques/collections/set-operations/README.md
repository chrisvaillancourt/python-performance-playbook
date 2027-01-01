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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 28 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| members in both sets | `{x for x in a if x in b}` | 688 µs ±23%, baseline | 587 µs ±14%, baseline | 759 µs ±15%, baseline |
| members in both sets | `a & b` | 385 µs ±14%, 1.79× faster | 384 µs ±9%, 1.53× faster | 408 µs ±10%, 1.86× faster |
| any overlap, when there is none | `loop with return` | 75.3 µs ±22%, baseline | 52.2 µs ±18%, baseline | 81.3 µs ±1%, baseline |
| any overlap, when there is none | `not b.isdisjoint(a)` | 47.7 µs ±34%, within noise | 40.2 µs ±18%, within noise | 38.7 µs ±10%, 2.10× faster |
| missing keys, half of 10,000 | `{k for k in old if k not in new}` | 529 µs ±17%, baseline | 499 µs ±21%, baseline | 535 µs ±13%, baseline |
| missing keys, half of 10,000 | `old.keys() - new.keys()` | 407 µs ±35%, within noise | 364 µs ±11%, within noise | 396 µs ±8%, 1.35× faster |
| missing keys, 1% of 10,000 | `{k for k in old if k not in new}` | 324 µs ±31%, baseline | 230 µs ±18%, baseline | 298 µs ±15%, baseline |
| missing keys, 1% of 10,000 | `old.keys() - new.keys()` | 325 µs ±17%, within noise | 303 µs ±9%, 1.32× slower | 359 µs ±19%, within noise |
| missing keys, 5 of 10, new has 100,000 | `{k for k in old if k not in new}` | 300 ns ±18%, baseline | 269 ns ±14%, baseline | 332 ns ±8%, baseline |
| missing keys, 5 of 10, new has 100,000 | `old.keys() - new.keys()` | 1.43 ms ±21%, 4762.67× slower | 1.25 ms ±11%, 4665.64× slower | 1.59 ms ±7%, 4789.09× slower |
| changed items, 1% of 10,000 | `{k: v for k, v in new.items() if ...}` | 560 µs ±19%, baseline | 424 µs ±28%, baseline | 586 µs ±19%, baseline |
| changed items, 1% of 10,000 | `dict(new.items() - old.items())` | 905 µs ±17%, 1.62× slower | 1.01 ms ±19%, 2.37× slower | 966 µs ±15%, 1.65× slower |

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [Dictionary view objects](https://docs.python.org/3.15/builtins/stdtypes.html#dictionary-view-objects)
- [`dictviews_sub` in the CPython source](https://github.com/python/cpython/blob/3.15/Objects/dictobject.c)

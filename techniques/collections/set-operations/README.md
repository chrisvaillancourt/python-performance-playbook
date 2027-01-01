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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| members in both sets | `{x for x in a if x in b}` | 245 µs ±2%, baseline | 209 µs ±2%, baseline | 339 µs ±1%, baseline |
| members in both sets | `a & b` | 111 µs ±4%, 2.20× faster | 109 µs ±2%, 1.91× faster | 123 µs ±2%, 2.77× faster |
| any overlap, when there is none | `any(x in b for x in a)` | 86.9 µs ±1%, baseline | 68.6 µs ±1%, baseline | 101 µs ±1%, baseline |
| any overlap, when there is none | `not b.isdisjoint(a)` | 30.9 µs ±1%, 2.81× faster | 31.5 µs ±2%, 2.18× faster | 81.5 µs ±5%, 1.24× faster |
| keys missing from another dict | `{k for k in old if k not in new}` | 242 µs ±3%, baseline | 206 µs ±2%, baseline | 282 µs ±1%, baseline |
| keys missing from another dict | `old.keys() - new.keys()` | 161 µs ±3%, 1.50× faster | 166 µs ±1%, 1.24× faster | 226 µs ±16%, 1.25× faster |

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [Dictionary view objects](https://docs.python.org/3.15/builtins/stdtypes.html#dictionary-view-objects)
- [`dictviews_sub` in the CPython source](https://github.com/python/cpython/blob/3.15/Objects/dictobject.c)

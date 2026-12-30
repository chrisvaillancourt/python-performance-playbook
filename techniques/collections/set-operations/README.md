# Let set operators do the loop

`a & b` was 2.20× faster than a set comprehension that tests each member. `isdisjoint` was 2.81× faster than `any(x in b for x in a)`. The views of a dict support the same operators, and `old.keys() - new.keys()` was 1.50× faster than the comprehension.

```python
common = allowed & requested
if not blocked.isdisjoint(tags):  # True if at least one tag is blocked
    reject()
removed = old.keys() - new.keys()  # no need to build sets first
changed = dict(new.items() - old.items())
```

## Use it when

- You compare two collections: permissions, configurations, old and new versions of a table.

## Don't use it when

- You need the order of the original. Sets don't keep it.
- One side is a short list and the other a large set. `[x for x in few if x in many]` touches only the few items, while `set(few) & many` first builds a set. `many.intersection(few)` takes any iterable.
- The values can't be hashed. `items()` needs hashable values for `-` and `&`.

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

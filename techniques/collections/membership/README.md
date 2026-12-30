# Keep a set for membership tests, at any size

A set that already exists was faster than a list even with two items (1.44×). With ten it was 4.00× faster, and with 100 items 30.8×. The advice that a list wins for a handful of items doesn't hold here.

```python
ALLOWED = {"GET", "HEAD"}  # built once
known = set(rows)  # once, before the loop
new = [row for row in incoming if row not in known]
```

What you must avoid is `value in set(items)` inside the loop, which builds the set again for each test.

## Use it when

- You test the same collection more than once.
- The collection is a constant. The compiler turns `x in {"a", "b"}` into a `frozenset` that is built once.

## Don't use it when

- You test one time only. Building a set reads the whole list, and a list search stops at the first match.
- The items aren't hashable, or duplicates or order matter. Keep the list, and add a set beside it.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 2 items | `list` | 21.5 µs ±1%, baseline | 18.3 µs ±1%, baseline | 24.4 µs ±2%, baseline |
| 2 items | `set` | 15 µs ±2%, 1.44× faster | 12.2 µs ±7%, 1.50× faster | 17.6 µs ±2%, 1.39× faster |
| 2 items | `set(items), built on each run` | 15.2 µs ±1%, 1.42× faster | 12.5 µs ±2%, 1.46× faster | 18.1 µs ±2%, 1.35× faster |
| 10 items | `list` | 60.1 µs ±1%, baseline | 59.3 µs ±5%, baseline | 66 µs ±2%, baseline |
| 10 items | `set` | 15 µs ±2%, 4.00× faster | 12 µs ±2%, 4.93× faster | 17.6 µs ±2%, 3.75× faster |
| 10 items | `set(items), built on each run` | 15.2 µs ±2%, 3.95× faster | 12.3 µs ±2%, 4.81× faster | 18 µs ±2%, 3.67× faster |
| 100 items | `list` | 461 µs ±2%, baseline | 466 µs ±2%, baseline | 476 µs ±1%, baseline |
| 100 items | `set` | 15 µs ±2%, 30.75× faster | 12 µs ±2%, 38.72× faster | 17.1 µs ±2%, 27.76× faster |
| 100 items | `set(items), built on each run` | 16 µs ±2%, 28.80× faster | 13.1 µs ±2%, 35.55× faster | 18.4 µs ±2%, 25.81× faster |

Each run tests 1,000 strings, half of which are present. The third variant builds one set and then does all 1,000 tests.

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)

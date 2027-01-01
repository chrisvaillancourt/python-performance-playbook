# Keep a set for membership tests, except for a few enum members

A set that already exists was @@ratio: 10 strings / set@@ faster than a list with ten strings, and @@ratio: 100 strings / set@@ with 100. That holds if Python already knows the hashes of the tested strings. For strings just split from a text, a set of ten was still @@ratio: 10 strings, values split from a text / set@@ faster, splitting included. With two strings the set was @@ratio: 2 strings / set@@ faster or level.

Members of an `Enum` are the exception, because Python code computes their hash. A set of two was @@ratio: 2 enum members / set@@ slower than a list. `StrEnum` and `IntEnum` aren't affected.

```python
ALLOWED = {"GET", "HEAD"}  # built once
known = set(rows)  # once, before the loop
new = [row for row in incoming if row not in known]
done = status in (Status.PAID, Status.SENT)  # enum members: a tuple
```

Avoid `value in set(items)` inside the loop, which builds a set for each test. Braces around names do the same: `x in {Status.OPEN, Status.PAID}` was @@ratio: 2 enum members, written in place / x in {Status.OPEN, Status.PAID}@@ slower than with parentheses. Only for literals, as in `x in {"a", "b"}`, does the compiler make a `frozenset` once.

## Use it when

- You test the same collection more than once.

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

Each run tests 1,000 values, half of which are present. `built on each run` means one set for all 1,000 tests.

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [`Enum.__hash__` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/enum.py)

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 34 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 2 strings | `list` | 26.5 µs ±27%, baseline | 25.9 µs ±21%, baseline | 29.9 µs ±24%, baseline |
| 2 strings | `set` | 15.2 µs ±9%, 1.75× faster | 16.3 µs ±12%, 1.58× faster | 19.4 µs ±28%, within noise |
| 10 strings | `list` | 72.6 µs ±27%, baseline | 75.7 µs ±27%, baseline | 75.3 µs ±23%, baseline |
| 10 strings | `set` | 15.4 µs ±21%, 4.73× faster | 19.1 µs ±22%, 3.97× faster | 17.2 µs ±7%, 4.39× faster |
| 100 strings | `list` | 484 µs ±5%, baseline | 621 µs ±26%, baseline | 558 µs ±22%, baseline |
| 100 strings | `set` | 13.9 µs ±2%, 34.77× faster | 18.5 µs ±22%, 33.53× faster | 19.8 µs ±31%, 28.25× faster |
| 100 strings | `set(items), built on each run` | 15.3 µs ±5%, 31.57× faster | 11.8 µs ±26%, 52.55× faster | 17.7 µs ±6%, 31.53× faster |
| 2 strings, values split from a text | `list` | 41.9 µs ±5%, baseline | 46 µs ±25%, baseline | 52.9 µs ±2%, baseline |
| 2 strings, values split from a text | `set` | 44.1 µs ±12%, within noise | 50.2 µs ±23%, within noise | 57.7 µs ±2%, 1.09× slower |
| 10 strings, values split from a text | `list` | 122 µs ±26%, baseline | 116 µs ±25%, baseline | 102 µs ±7%, baseline |
| 10 strings, values split from a text | `set` | 53.5 µs ±22%, 2.27× faster | 47.2 µs ±19%, 2.47× faster | 67.7 µs ±15%, 1.50× faster |
| 2 enum members | `list` | 31 µs ±25%, baseline | 17.4 µs ±12%, baseline | 37.3 µs ±25%, baseline |
| 2 enum members | `set` | 57.7 µs ±16%, 1.86× slower | 50.1 µs ±9%, 2.89× slower | 65.7 µs ±17%, 1.76× slower |
| 2 enum members, written in place | `x in (Status.OPEN, Status.PAID)` | 40.2 µs ±24%, baseline | 41.8 µs ±36%, baseline | 46 µs ±19%, baseline |
| 2 enum members, written in place | `x in {Status.OPEN, Status.PAID}` | 235 µs ±26%, 5.84× slower | 230 µs ±25%, 5.49× slower | 214 µs ±22%, 4.65× slower |

Each run tests 1,000 values, half of which are present. `built on each run` means one set for all 1,000 tests.

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [`Enum.__hash__` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/enum.py)

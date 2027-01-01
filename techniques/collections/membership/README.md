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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 2 strings | `list` | 21.2 µs ±1%, baseline | 22 µs ±1%, baseline | 23 µs ±1%, baseline |
| 2 strings | `set` | 14.3 µs ±3%, 1.48× faster | 14.9 µs ±2%, 1.48× faster | 16.4 µs ±3%, 1.40× faster |
| 10 strings | `list` | 61.2 µs ±1%, baseline | 61.9 µs ±1%, baseline | 65.5 µs ±1%, baseline |
| 10 strings | `set` | 14 µs ±2%, 4.38× faster | 14.8 µs ±2%, 4.17× faster | 16.3 µs ±3%, 4.02× faster |
| 100 strings | `list` | 478 µs ±1%, baseline | 478 µs ±1%, baseline | 508 µs ±13%, baseline |
| 100 strings | `set` | 13.8 µs ±1%, 34.61× faster | 14.9 µs ±11%, 31.97× faster | 15.9 µs ±3%, 31.99× faster |
| 100 strings | `set(items), built on each run` | 15 µs ±1%, 31.74× faster | 9.95 µs ±9%, 47.98× faster | 16.9 µs ±3%, 30.13× faster |
| 2 strings, values split from a text | `list` | 41 µs ±0%, baseline | 38.5 µs ±8%, baseline | 52 µs ±2%, baseline |
| 2 strings, values split from a text | `set` | 42.1 µs ±1%, 1.03× slower | 38.7 µs ±9%, within noise | 55.1 µs ±2%, 1.06× slower |
| 10 strings, values split from a text | `list` | 81.8 µs ±1%, baseline | 83.4 µs ±1%, baseline | 93.3 µs ±2%, baseline |
| 10 strings, values split from a text | `set` | 42.4 µs ±1%, 1.93× faster | 39.3 µs ±11%, 2.12× faster | 57.2 µs ±1%, 1.63× faster |
| 2 enum members | `list` | 19.9 µs ±1%, baseline | 15.4 µs ±1%, baseline | 22.1 µs ±1%, baseline |
| 2 enum members | `set` | 51.8 µs ±2%, 2.60× slower | 47.5 µs ±4%, 3.07× slower | 53.3 µs ±2%, 2.42× slower |
| 2 enum members, written in place | `x in (Status.OPEN, Status.PAID)` | 34.2 µs ±1%, baseline | 27.8 µs ±2%, baseline | 36.2 µs ±1%, baseline |
| 2 enum members, written in place | `x in {Status.OPEN, Status.PAID}` | 168 µs ±2%, 4.91× slower | 164 µs ±6%, 5.90× slower | 193 µs ±21%, 5.33× slower |

Each run tests 1,000 values, half of which are present. `built on each run` means one set for all 1,000 tests.

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [`Enum.__hash__` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/enum.py)

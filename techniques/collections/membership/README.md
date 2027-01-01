# Keep a set for membership tests, except for a few enum members

A set that already exists was @@default: 10 strings / set@@ than a list with ten strings, and @@default: 100 strings / set@@ with 100. That holds if Python already knows the hashes of the tested strings. For strings just split from a text, a set of ten was still @@default: 10 strings, values split from a text / set@@, splitting included. With two strings the set was @@default: 2 strings / set@@ if the hashes were known, and level for strings just split.

Members of an `Enum` are the exception, because Python code computes their hash. A set of two was @@default: 2 enum members / set@@ than a list. `StrEnum` and `IntEnum` aren't affected.

```python
ALLOWED = {"GET", "HEAD"}  # built once
known = set(rows)  # once, before the loop
new = [row for row in incoming if row not in known]
done = status in (Status.PAID, Status.SENT)  # enum members: a tuple
```

Avoid `value in set(items)` inside the loop, which builds a set for each test. Braces around names do the same: `x in {Status.OPEN, Status.PAID}` was @@default: 2 enum members, written in place / x in {Status.OPEN, Status.PAID}@@ than with parentheses. Only for literals, as in `x in {"a", "b"}`, does the compiler make a `frozenset` once.

## Use it when

- You test the same collection more than once.

## Don't use it when

- You test one time only. Building a set reads the whole list, and a list search stops at the first match.
- The items aren't hashable, or duplicates or order matter. Keep the list, and add a set beside it.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 16 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 2 strings | `list` | 272 µs ±1%, baseline | 223 µs ±2%, baseline | 302 µs ±1%, baseline |
| 2 strings | `set` | 206 µs ±1%, 1.32× faster | 168 µs ±10%, 1.33× faster | 231 µs ±6%, 1.31× faster |
| 10 strings | `list` | 678 µs ±3%, baseline | 645 µs ±11%, baseline | 761 µs ±15%, baseline |
| 10 strings | `set` | 238 µs ±6%, 2.84× faster | 183 µs ±6%, 3.52× faster | 247 µs ±4%, 3.08× faster |
| 100 strings | `list` | 4.8 ms ±1%, baseline | 4.75 ms ±1%, baseline | 5.24 ms ±14%, baseline |
| 100 strings | `set` | 230 µs ±16%, 20.92× faster | 175 µs ±4%, 27.14× faster | 249 µs ±17%, 21.02× faster |
| 2 strings, values split from a text | `list` | 571 µs ±4%, baseline | 540 µs ±15%, baseline | 662 µs ±2%, baseline |
| 2 strings, values split from a text | `set` | 577 µs ±4%, within noise | 526 µs ±17%, within noise | 726 µs ±14%, within noise |
| 10 strings, values split from a text | `list` | 1.11 ms ±24%, baseline | 961 µs ±5%, baseline | 1.16 ms ±17%, baseline |
| 10 strings, values split from a text | `set` | 599 µs ±7%, 1.86× faster | 522 µs ±14%, 1.84× faster | 738 µs ±16%, 1.58× faster |
| 2 enum members | `list` | 278 µs ±2%, baseline | 233 µs ±18%, baseline | 307 µs ±1%, baseline |
| 2 enum members | `set` | 633 µs ±5%, 2.27× slower | 564 µs ±7%, 2.42× slower | 640 µs ±3%, 2.08× slower |
| 2 enum members, written in place | `x in (Status.OPEN, Status.PAID)` | 405 µs ±0%, baseline | 341 µs ±11%, baseline | 445 µs ±6%, baseline |
| 2 enum members, written in place | `x in {Status.OPEN, Status.PAID}` | 1.74 ms ±2%, 4.29× slower | 1.8 ms ±22%, 5.29× slower | 1.89 ms ±9%, 4.25× slower |

Each run tests 10,000 values in random order, half of which are present.

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [`Enum.__hash__` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/enum.py)

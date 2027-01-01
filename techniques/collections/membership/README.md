# Keep a set for membership tests, except for a few enum members

A set that already exists was 2.78× faster than a list with ten strings, and about 21× faster with 100. That holds if Python already knows the hashes of the tested strings. For strings just split from a text, a set of ten was still 1.7 to 1.9× faster, splitting included. With two strings the set was 1.32× faster if the hashes were known, and level for strings just split.

Members of an `Enum` are the exception, because Python code computes their hash. A set of two was 2.27× slower than a list. `StrEnum` and `IntEnum` aren't affected.

```python
ALLOWED = {"GET", "HEAD"}  # built once
known = set(rows)  # once, before the loop
new = [row for row in incoming if row not in known]
done = status in (Status.PAID, Status.SENT)  # enum members: a tuple
```

Avoid `value in set(items)` inside the loop, which builds a set for each test. Braces around names do the same: `x in {Status.OPEN, Status.PAID}` was 4.29× slower than with parentheses. Only for literals, as in `x in {"a", "b"}`, does the compiler make a `frozenset` once.

## Use it when

- You test the same collection more than once.

## Don't use it when

- You test one time only. Building a set reads the whole list, and a list search stops at the first match.
- The items aren't hashable, or duplicates or order matter. Keep the list, and add a set beside it.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 6 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 2 strings | `list` | 272 µs ±1%, baseline | 220 µs ±1%, baseline | 322 µs ±16%, baseline |
| 2 strings | `set` | 207 µs ±1%, 1.32× faster | 171 µs ±10%, 1.29× faster | 223 µs ±1%, 1.44× faster |
| 10 strings | `list` | 670 µs ±0%, baseline | 628 µs ±4%, baseline | 723 µs ±0%, baseline |
| 10 strings | `set` | 241 µs ±5%, 2.78× faster | 187 µs ±9%, 3.36× faster | 248 µs ±5%, 2.92× faster |
| 100 strings | `list` | 4.81 ms ±1%, baseline | 4.84 ms ±10%, baseline | 4.99 ms ±1%, baseline |
| 100 strings | `set` | 217 µs ±3%, 22.15× faster | 185 µs ±17%, 26.22× faster | 231 µs ±3%, 21.63× faster |
| 2 strings, values split from a text | `list` | 572 µs ±3%, baseline | 508 µs ±1%, baseline | 646 µs ±2%, baseline |
| 2 strings, values split from a text | `set` | 599 µs ±10%, within noise | 503 µs ±4%, within noise | 680 µs ±3%, 1.05× slower |
| 10 strings, values split from a text | `list` | 989 µs ±0%, baseline | 956 µs ±8%, baseline | 1.08 ms ±1%, baseline |
| 10 strings, values split from a text | `set` | 577 µs ±2%, 1.71× faster | 506 µs ±7%, 1.89× faster | 699 µs ±11%, 1.54× faster |
| 2 enum members | `list` | 277 µs ±1%, baseline | 223 µs ±3%, baseline | 304 µs ±0%, baseline |
| 2 enum members | `set` | 627 µs ±6%, 2.27× slower | 547 µs ±2%, 2.46× slower | 627 µs ±2%, 2.07× slower |
| 2 enum members, written in place | `x in (Status.OPEN, Status.PAID)` | 405 µs ±1%, baseline | 338 µs ±6%, baseline | 439 µs ±1%, baseline |
| 2 enum members, written in place | `x in {Status.OPEN, Status.PAID}` | 1.74 ms ±3%, 4.29× slower | 1.65 ms ±2%, 4.89× slower | 1.8 ms ±1%, 4.10× slower |

Each run tests 10,000 values in random order, half of which are present.

## Sources

- [Set types](https://docs.python.org/3.15/builtins/stdtypes.html#set-types-set-frozenset)
- [`Enum.__hash__` in the CPython source](https://github.com/python/cpython/blob/3.15/Lib/enum.py)

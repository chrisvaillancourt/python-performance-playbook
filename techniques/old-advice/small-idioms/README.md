# Know which small idioms still matter

Four pairs of spellings that performance tips often mention, measured on 3.15. Three still hold: `{}` beats `dict()` by 1.60×, `x * x` beats `x**2` by 1.41×, and `is None` beats `== None` by 1.58×. The fourth is false: `enumerate(xs)` was 1.11× slower than `range(len(xs))` when the loop needs both the index and the item.

```python
options = {}  # not dict()
area = side * side  # not side**2, when the exponent is a small constant
missing = value is None  # not == None
numbered = [f"{i}: {x}" for i, x in enumerate(items)]  # for reading; not faster than indexing
```

Each of the first three saves between 6 and 14 nanoseconds. They are good habits, not optimizations to go looking for. A hot loop has to run millions of times before any of them shows up in a profile.

## Use it when

- You write new code. The faster spelling of the first three is also the clearer one.
- A profile points at a numeric loop with `** 2` in it.

## Don't use it when

- You would change `enumerate` back to `range(len(...))`. The loss is about 2 ns for each item, and the code reads worse.
- You would touch working code only for this.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| empty dict | `dict()` | 37.7 ns ±2%, baseline | 37.5 ns ±2%, baseline | 42.1 ns ±3%, baseline |
| empty dict | `{}` | 23.6 ns ±2%, 1.60× faster | 25.5 ns ±1%, 1.47× faster | 25.3 ns ±3%, 1.67× faster |
| square | `x**2` | 21.7 µs ±6%, baseline | 18.9 µs ±2%, baseline | 24.9 µs ±3%, baseline |
| square | `x * x` | 15.4 µs ±1%, 1.41× faster | 12.4 µs ±1%, 1.53× faster | 17.4 µs ±1%, 1.43× faster |
| index and item | `range(len(xs))` | 19.2 µs ±1%, baseline | 13.4 µs ±3%, baseline | 24.2 µs ±1%, baseline |
| index and item | `enumerate(xs)` | 21.3 µs ±1%, 1.11× slower | 16 µs ±1%, 1.20× slower | 25.9 µs ±8%, within noise |
| compare with None | `x == None` | 18.3 µs ±1%, baseline | 15.1 µs ±1%, baseline | 20 µs ±1%, baseline |
| compare with None | `x is None` | 11.6 µs ±1%, 1.58× faster | 8.33 µs ±1%, 1.81× faster | 13.8 µs ±2%, 1.46× faster |

The empty dict is one call. The other cases handle 1,000 items in each run.

## Sources

- [PEP 8 on comparing with `None`](https://peps.python.org/pep-0008/#programming-recommendations)
- [`enumerate`](https://docs.python.org/3.15/builtins/functions.html#enumerate)

# Know which small idioms still matter

Four pairs of spellings that performance tips often mention, measured on 3.15. Three still hold: `{}` was @@ratio: {} against dict()@@ than `dict()`, `is None` @@ratio: x is None against x == None@@ than `== None`, and `x * x` @@ratio: x * x against x**2, integers@@ than `x**2` for integers and @@ratio: x * x against x**2, floats@@ for floats.

The fourth doesn't: `enumerate(xs)` was @@ratio: enumerate against range(len(xs)), index and item@@ than `range(len(xs))` when the loop used the item once, and @@ratio: enumerate against range(len(xs)), the item twice@@ when it used it twice.

```python
options = {}  # not dict()
area = side * side  # not side**2, when the exponent is a small constant
missing = value is None  # not == None
numbered = [f"{i}: {x}" for i, x in enumerate(items)]  # for reading, not for speed
```

Each of the first three saves between @@smallest saving per item, in ns@@ and @@largest saving per item, in ns@@ nanoseconds. They are good habits, not optimizations to go looking for. A hot loop has to run millions of times before any of them shows up in a profile.

## Use it when

- You write new code. The faster spelling of the first three is also the clearer one.
- A profile points at a numeric loop with `** 2` in it, above all one with floats.

## Don't use it when

- You would change `enumerate` back to `range(len(...))`. There is next to nothing to gain, and the code reads worse.
- You would touch working code only for this. With floats, `x * x` and `x**2` can also differ in the last digit.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| empty dict | `dict()` | 38.3 ns ±2%, baseline | 39 ns ±2%, baseline | 42 ns ±2%, baseline |
| empty dict | `{}` | 25.7 ns ±7%, 1.49× faster | 26.1 ns ±3%, 1.50× faster | 25.4 ns ±2%, 1.65× faster |
| square of an integer | `x**2` | 24 µs ±2%, baseline | 20.2 µs ±2%, baseline | 28.1 µs ±1%, baseline |
| square of an integer | `x * x` | 17.1 µs ±2%, 1.40× faster | 14 µs ±3%, 1.44× faster | 19.9 µs ±2%, 1.41× faster |
| square of a float | `x**2` | 39 µs ±1%, baseline | 32.9 µs ±2%, baseline | 41.7 µs ±3%, baseline |
| square of a float | `x * x` | 15.9 µs ±8%, 2.45× faster | 13 µs ±1%, 2.54× faster | 18.5 µs ±1%, 2.25× faster |
| compare with None | `x == None` | 19.1 µs ±2%, baseline | 16.6 µs ±1%, baseline | 22.2 µs ±2%, baseline |
| compare with None | `x is None` | 12.9 µs ±1%, 1.48× faster | 9.23 µs ±1%, 1.80× faster | 15.6 µs ±2%, 1.42× faster |
| index and item | `range(len(xs))` | 20.7 µs ±1%, baseline | 13.8 µs ±3%, baseline | 25.9 µs ±2%, baseline |
| index and item | `enumerate(xs)` | 23.3 µs ±2%, 1.13× slower | 18.6 µs ±2%, 1.35× slower | 28.5 µs ±2%, 1.10× slower |
| index, and the item twice | `range(len(xs))` | 30.2 µs ±2%, baseline | 19 µs ±4%, baseline | 39.3 µs ±2%, baseline |
| index, and the item twice | `enumerate(xs)` | 29.4 µs ±6%, within noise | 20.1 µs ±2%, 1.06× slower | 37.1 µs ±1%, 1.06× faster |

The empty dict is one call. The other cases handle 1,000 items in each run.

## Sources

- [PEP 8 on comparing with `None`](https://peps.python.org/pep-0008/#programming-recommendations)
- [`enumerate`](https://docs.python.org/3.15/builtins/functions.html#enumerate)

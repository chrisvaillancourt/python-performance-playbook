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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 25 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| empty dict | `dict()` | 40.4 ns ±7%, baseline | 42.3 ns ±15%, baseline | 43.3 ns ±4%, baseline |
| empty dict | `{}` | 29.7 ns ±26%, 1.36× faster | 30.1 ns ±22%, within noise | 27.7 ns ±12%, 1.56× faster |
| square of an integer | `x**2` | 28.3 µs ±26%, baseline | 23.9 µs ±23%, baseline | 29.5 µs ±16%, baseline |
| square of an integer | `x * x` | 17.9 µs ±11%, 1.58× faster | 16.5 µs ±23%, within noise | 23 µs ±24%, within noise |
| square of a float | `x**2` | 45.1 µs ±25%, baseline | 45.2 µs ±30%, baseline | 42.6 µs ±1%, baseline |
| square of a float | `x * x` | 17.4 µs ±18%, 2.59× faster | 14.8 µs ±20%, 3.05× faster | 20.8 µs ±22%, 2.05× faster |
| compare with None | `x == None` | 20.6 µs ±8%, baseline | 19.4 µs ±24%, baseline | 23.4 µs ±8%, baseline |
| compare with None | `x is None` | 13.8 µs ±13%, 1.50× faster | 9.8 µs ±16%, 1.98× faster | 18.1 µs ±21%, within noise |
| index and item | `range(len(xs))` | 23.2 µs ±24%, baseline | 14.4 µs ±4%, baseline | 27.9 µs ±10%, baseline |
| index and item | `enumerate(xs)` | 24.1 µs ±3%, within noise | 20.5 µs ±17%, 1.43× slower | 31.2 µs ±17%, within noise |
| index, and the item twice | `range(len(xs))` | 32.3 µs ±6%, baseline | 21.8 µs ±26%, baseline | 41.1 µs ±7%, baseline |
| index, and the item twice | `enumerate(xs)` | 31.5 µs ±19%, within noise | 22.6 µs ±17%, within noise | 37.6 µs ±3%, within noise |

The empty dict is one call. The other cases handle 1,000 items in each run.

## Sources

- [PEP 8 on comparing with `None`](https://peps.python.org/pep-0008/#programming-recommendations)
- [`enumerate`](https://docs.python.org/3.15/builtins/functions.html#enumerate)

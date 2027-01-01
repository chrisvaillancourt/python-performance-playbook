# Expect less from replacing `append` loops

A comprehension is still faster than an `append` loop, but the gap has shrunk. It was @@ratio: comprehension against append loop, a list of x * 2@@ when each item needed one multiplication and @@ratio: comprehension against append loop, a list of str(x)@@ when each item needed a call to `str()`. `map()` with a lambda was @@ratio: map(lambda) against append loop, a list of x * 2@@ than the loop.

Sets gain more and dicts nothing worth having: a set comprehension was @@ratio: comprehension against add loop, a set@@ than calling `add`, and a dict comprehension @@ratio: comprehension against out[x] = ... loop, a dict@@ than `out[x] = ...`.

```python
doubled = [x * 2 for x in xs]  # an expression: use a comprehension
texts = list(map(str, xs))  # one existing built-in: map() is as good or better
doubled = list(map(lambda x: x * 2, xs))  # don't
```

The more work each item needs, the less the kind of loop matters.

## Use it when

- The loop only builds a list, set or dict. The comprehension is shorter, and for lists and sets faster as well.
- On the free-threaded build, where the gain for a list is larger: @@ratio: comprehension against append loop, a list of x * 2, free-threaded@@ in the first case. There, each `append` call locks the list, and a comprehension doesn't need to.
- `map()` fits when the function already exists and is written in C, such as `str`, `int` or `str.strip`.

## Don't use it when

- The body has several statements, or handles errors. Squeezing them into an expression costs more in reading than it saves in time.
- You only need the total, the first match or the maximum. See [Aggregation](../../collections/aggregation/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 14 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| a list of `x * 2` | `append loop` | 22 µs ±9%, baseline | 15.6 µs ±8%, baseline | 30.7 µs ±7%, baseline |
| a list of `x * 2` | `comprehension` | 19.4 µs ±19%, within noise | 14.5 µs ±4%, within noise | 21.3 µs ±9%, 1.44× faster |
| a list of `x * 2` | `map(lambda)` | 35.9 µs ±21%, 1.63× slower | 36.4 µs ±15%, 2.33× slower | 34.4 µs ±16%, within noise |
| a list of `str(x)` | `append loop` | 47.9 µs ±18%, baseline | 38.2 µs ±16%, baseline | 50.1 µs ±5%, baseline |
| a list of `str(x)` | `comprehension` | 46.4 µs ±20%, within noise | 38.9 µs ±24%, within noise | 46.4 µs ±15%, within noise |
| a list of `str(x)` | `map(str)` | 39.2 µs ±9%, within noise | 42.9 µs ±21%, within noise | 38.9 µs ±2%, 1.29× faster |
| a set of `x * 2` | `add loop` | 31.2 µs ±24%, baseline | 24.6 µs ±16%, baseline | 36.1 µs ±2%, baseline |
| a set of `x * 2` | `comprehension` | 21.7 µs ±8%, 1.44× faster | 19.6 µs ±4%, 1.25× faster | 24 µs ±1%, 1.50× faster |
| a dict of `x * 2` | `out[x] = ... loop` | 32.2 µs ±26%, baseline | 31.9 µs ±9%, baseline | 35.9 µs ±1%, baseline |
| a dict of `x * 2` | `comprehension` | 29.7 µs ±22%, within noise | 24.1 µs ±7%, 1.32× faster | 36.2 µs ±5%, within noise |

Each run handles 1,000 integers.

## Sources

- [PEP 709: Inlined comprehensions](https://peps.python.org/pep-0709/), the change in 3.12 that removed the hidden function call
- [`map`](https://docs.python.org/3.15/builtins/functions.html#map)

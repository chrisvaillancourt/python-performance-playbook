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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| a list of `x * 2` | `append loop` | 20.2 µs ±1%, baseline | 15.3 µs ±2%, baseline | 32.2 µs ±20%, baseline |
| a list of `x * 2` | `comprehension` | 17.5 µs ±1%, 1.16× faster | 14.3 µs ±1%, 1.07× faster | 22.4 µs ±25%, within noise |
| a list of `x * 2` | `map(lambda)` | 33 µs ±19%, 1.63× slower | 34.2 µs ±2%, 2.24× slower | 32.7 µs ±4%, within noise |
| a list of `str(x)` | `append loop` | 41.9 µs ±1%, baseline | 35.4 µs ±1%, baseline | 52.8 µs ±22%, baseline |
| a list of `str(x)` | `comprehension` | 37.8 µs ±1%, 1.11× faster | 34.2 µs ±1%, 1.03× faster | 43.1 µs ±1%, within noise |
| a list of `str(x)` | `map(str)` | 36.7 µs ±1%, 1.14× faster | 36.7 µs ±1%, 1.04× slower | 38.4 µs ±1%, 1.37× faster |
| a set of `x * 2` | `add loop` | 27.8 µs ±1%, baseline | 22.5 µs ±1%, baseline | 35.9 µs ±1%, baseline |
| a set of `x * 2` | `comprehension` | 20.9 µs ±2%, 1.33× faster | 19.3 µs ±2%, 1.17× faster | 23.8 µs ±0%, 1.51× faster |
| a dict of `x * 2` | `out[x] = ... loop` | 27.4 µs ±1%, baseline | 30.6 µs ±1%, baseline | 35.7 µs ±1%, baseline |
| a dict of `x * 2` | `comprehension` | 27.1 µs ±1%, within noise | 23.4 µs ±1%, 1.31× faster | 34.9 µs ±1%, 1.02× faster |

Each run handles 1,000 integers.

## Sources

- [PEP 709: Inlined comprehensions](https://peps.python.org/pep-0709/), the change in 3.12 that removed the hidden function call
- [`map`](https://docs.python.org/3.15/builtins/functions.html#map)

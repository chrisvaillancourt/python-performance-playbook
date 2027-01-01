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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| an expression, `x * 2` | `append loop` | 15.5 µs ±1%, baseline | 10.6 µs ±1%, baseline | 25 µs ±2%, baseline |
| an expression, `x * 2` | `comprehension` | 12 µs ±1%, 1.29× faster | 9.11 µs ±1%, 1.17× faster | 14.5 µs ±0%, 1.73× faster |
| an expression, `x * 2` | `map(lambda)` | 24.3 µs ±1%, 1.57× slower | 27.5 µs ±1%, 2.58× slower | 26.1 µs ±1%, 1.04× slower |
| a built-in, `str(x)` | `append loop` | 37.7 µs ±1%, baseline | 31.9 µs ±1%, baseline | 44.7 µs ±3%, baseline |
| a built-in, `str(x)` | `comprehension` | 34.2 µs ±1%, 1.10× faster | 30.8 µs ±2%, 1.04× faster | 39.1 µs ±2%, 1.14× faster |
| a built-in, `str(x)` | `map(str)` | 32.1 µs ±2%, 1.18× faster | 31.9 µs ±1%, within noise | 34.8 µs ±2%, 1.29× faster |

Each run handles 1,000 integers.

## Sources

- [PEP 709: Inlined comprehensions](https://peps.python.org/pep-0709/), the change in 3.12 that removed the hidden function call
- [`map`](https://docs.python.org/3.15/builtins/functions.html#map)

# Stop hoisting `append` out of loops

Copying a method to a local name before a loop (`append = items.append`) used to save an attribute lookup on every pass. For `list.append` it now makes the loop slower: @@ratio: append hoisted against out.append(x)@@ on the default build and @@ratio: append hoisted against out.append(x), JIT@@ with the JIT.

For other methods it makes little difference. Hoisting made `set.add` @@ratio: add hoisted against seen.add(x)@@, `dict.get` @@ratio: get hoisted against lengths.get(x, 0)@@ and a method written in Python @@ratio: apply hoisted against scale.apply(x)@@.

```python
# Leave it like this
for item in items:
    out.append(item * 2)

# Slower, and harder to read
append = out.append
for item in items:
    append(item * 2)
```

The interpreter now replaces a method call that it sees often with a specialized instruction. After a few passes, `out.append(x)` runs as `LOAD_ATTR_METHOD_NO_DICT` and `CALL_LIST_APPEND`, which append without creating a method object or making a general call. No other method has an instruction of its own. A hoisted `append` hides the list from the interpreter, so it falls back to `CALL_BUILTIN_O`. You can check your own function with `dis.dis(function, adaptive=True)` after calling it a few times.

## Use it when

- You find a hoisted `append` in a hot loop. Put the method call back and measure.
- You review code that hoists methods "for speed".

## Don't use it when

- The name replaces a long chain of plain attributes, such as `self.config.limits.maximum`. That is one lookup for each dot, and this benchmark doesn't cover it.
- The name replaces a function of a module, such as `math.sqrt`. See [Local copies](../local-copies/README.md).
- A comprehension can replace the loop. It beats both spellings. See [Append loops](../append-loops/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 24 timings varies by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| list.append | `out.append(x)` | 17 µs ±2%, baseline | 11.6 µs ±2%, baseline | 25.6 µs ±1%, baseline |
| list.append | `append = out.append` | 20.7 µs ±9%, 1.22× slower | 16.5 µs ±9%, 1.42× slower | 30.5 µs ±1%, 1.19× slower |
| set.add | `seen.add(x)` | 20.7 µs ±27%, baseline | 13.4 µs ±2%, baseline | 26.7 µs ±2%, baseline |
| set.add | `add = seen.add` | 18.1 µs ±2%, within noise | 14.5 µs ±2%, 1.09× slower | 27.8 µs ±7%, within noise |
| dict.get | `lengths.get(x, 0)` | 26.9 µs ±2%, baseline | 20.5 µs ±3%, baseline | 31.9 µs ±1%, baseline |
| dict.get | `get = lengths.get` | 25.6 µs ±1%, 1.05× faster | 20.7 µs ±2%, within noise | 30.9 µs ±2%, within noise |
| a method written in Python | `scale.apply(x)` | 28 µs ±0%, baseline | 21.4 µs ±5%, baseline | 31.9 µs ±9%, baseline |
| a method written in Python | `apply = scale.apply` | 29.4 µs ±1%, 1.05× slower | 24.1 µs ±0%, 1.12× slower | 32.4 µs ±0%, within noise |

Each run calls the method 1,000 times.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [`dis.dis`, with the `adaptive` parameter](https://docs.python.org/3.15/library/dis.html#dis.dis)

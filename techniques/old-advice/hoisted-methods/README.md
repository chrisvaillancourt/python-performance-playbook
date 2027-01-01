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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `out.append(x)` | 15.9 µs ±0% | baseline |
| default | `append = out.append` | 19.6 µs ±2% | 1.23× slower |
| default + JIT | `out.append(x)` | 11.2 µs ±2% | baseline |
| default + JIT | `append = out.append` | 15.4 µs ±1% | 1.37× slower |
| free-threaded | `out.append(x)` | 24.5 µs ±1% | baseline |
| free-threaded | `append = out.append` | 29.1 µs ±2% | 1.19× slower |

Each run calls the method 1,000 times.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [`dis.dis`, with the `adaptive` parameter](https://docs.python.org/3.15/library/dis.html#dis.dis)

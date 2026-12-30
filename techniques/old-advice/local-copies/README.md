# Don't copy globals into locals

Copying a module global into a local variable before a loop no longer makes a difference worth having. On the default build and with the JIT, the two versions were within noise. On the free-threaded build the local copy was 1.05× faster.

```python
SCALE = 3


def total(items):
    result = 0
    for item in items:
        result += item * SCALE  # no need for `scale = SCALE` first
    return result
```

A global read used to be a dictionary lookup. The interpreter now remembers where the value was and only checks that the module hasn't changed.

## Use it when

- You find `len = len` or `_sqrt = math.sqrt` in a signature or at the top of a function. Remove it.

## Don't use it when

- Several threads read the global on the free-threaded build, and it is a float, a string or a large integer that was made at run time. Then the copy matters a lot: four threads were 5.41× slower than one without it, and 2.47× faster with it. See [sharing objects](../../concurrency/sharing-objects/README.md).
- The local copy is there for correctness, for example because another thread may rebind the global halfway through.
- The value comes from calling something, such as a property or `len(items)`. Moving a call out of a loop still saves the call.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `global` | 15.7 µs ±1% | baseline |
| default | `local copy` | 15.3 µs ±6% | within noise |
| default + JIT | `global` | 10.6 µs ±1% | baseline |
| default + JIT | `local copy` | 10.6 µs ±1% | within noise |
| free-threaded | `global` | 18.7 µs ±1% | baseline |
| free-threaded | `local copy` | 17.8 µs ±1% | 1.05× faster |

Each run reads the global 1,000 times.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [What's New in Python 3.11: Specializing adaptive interpreter](https://docs.python.org/3.15/whatsnew/3.11.html#pep-659-specializing-adaptive-interpreter)

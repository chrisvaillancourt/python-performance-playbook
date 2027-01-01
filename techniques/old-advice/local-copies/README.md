# Don't copy globals into locals

Copying a module global into a local variable before a loop no longer makes a difference worth having: @@ratio: scale = SCALE against x * SCALE@@ for a number and @@ratio: _len = len against len(x)@@ for a call to `len`.

A function that is reached through its module, such as `math.sqrt`, is one more lookup on each pass. There the local copy was @@ratio: sqrt = math.sqrt against math.sqrt(x)@@. You get most of that without a copy in each function: `from math import sqrt` at the top of the module was @@ratio: from math import sqrt against math.sqrt(x)@@.

```python
from math import sqrt

SCALE = 3


def total(items):
    result = 0
    for item in items:
        result += sqrt(item) * SCALE  # no need for `scale = SCALE` first
    return result
```

A global read used to be a dictionary lookup. The interpreter now remembers where the value was and only checks that the module hasn't changed.

## Use it when

- You find `_len = len` in a signature or at the top of a function. Remove it.
- You find `_sqrt = math.sqrt` there. Import the name at the top of the module instead.

## Don't use it when

- Several threads read the global on the free-threaded build, and it is a float, a string or a large integer that was made at run time. Then the copy matters a lot: four threads were @@sharing-objects, ratio: add a global float, 4 threads@@ slower than one without it, and @@sharing-objects, ratio: add a global float, copied to a local first@@ faster with it. See [sharing objects](../../concurrency/sharing-objects/README.md).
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

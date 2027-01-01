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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 3 of 21 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| a number | `x * SCALE` | 17 µs ±12%, baseline | 11.1 µs ±0%, baseline | 19.9 µs ±3%, baseline |
| a number | `scale = SCALE before the loop` | 16.1 µs ±4%, within noise | 11.1 µs ±6%, within noise | 18.8 µs ±0%, 1.06× faster |
| a built-in | `len(x)` | 17.3 µs ±0%, baseline | 12.2 µs ±2%, baseline | 20.2 µs ±15%, baseline |
| a built-in | `_len = len before the loop` | 15.3 µs ±1%, 1.13× faster | 11.6 µs ±15%, within noise | 18.3 µs ±0%, within noise |
| a module's function | `math.sqrt(x)` | 28.3 µs ±1%, baseline | 22.3 µs ±2%, baseline | 33.7 µs ±1%, baseline |
| a module's function | `from math import sqrt at the top` | 25.1 µs ±1%, 1.13× faster | 21.5 µs ±3%, within noise | 30.9 µs ±2%, 1.09× faster |
| a module's function | `sqrt = math.sqrt before the loop` | 24.9 µs ±2%, 1.14× faster | 21.7 µs ±0%, 1.03× faster | 29.7 µs ±2%, 1.14× faster |

Each run reads the global 1,000 times.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [What's New in Python 3.11: Specializing adaptive interpreter](https://docs.python.org/3.15/whatsnew/3.11.html#pep-659-specializing-adaptive-interpreter)

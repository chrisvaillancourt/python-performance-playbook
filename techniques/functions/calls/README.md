# Take small function calls out of the hottest loops

A call to a small Python function still costs more than the work inside it. Writing the same expression in the loop was 1.53× faster on the default build and 1.78× faster with the JIT, which can compile through the call but doesn't remove its whole cost.

How you pass arguments matters too. Compared with positional arguments, keywords took 1.31× as long, a lambda around the call 1.41×, `functools.partial` 2.27×, and a wrapper with `*args, **kwargs` 4.90×.

```python
# In the one loop that matters, write the expression out
for value in values:
    total += 0 if value < 0 else 500 if value > 500 else value


# Elsewhere, better: pass the whole batch, so there is one call instead of thousands
def clamp_all(values):
    return [0 if v < 0 else 500 if v > 500 else v for v in values]
```

Changing a function to take a batch is usually the better fix. It keeps the logic in one place, and it also helps when the caller crosses a thread, process or network boundary.

## Use it when

- A profile shows a tiny function with a very large number of calls.
- A decorator that forwards `*args, **kwargs` sits on such a function. Every layer adds a call.

## Don't use it when

- The function does more than a few operations. The call is then a small share of the time.
- The loop runs hundreds of times, not millions. A call costs tens of nanoseconds.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| add 1,000 clamped values | `call a function` | 32.4 µs ±1%, baseline | 22.5 µs ±2%, baseline | 34.7 µs ±2%, baseline |
| add 1,000 clamped values | `same code in the loop` | 21.2 µs ±0%, 1.53× faster | 12.7 µs ±2%, 1.78× faster | 23.6 µs ±2%, 1.47× faster |
| 1,000 calls | `positional` | 28.7 µs ±2%, baseline | 18 µs ±1%, baseline | 30.2 µs ±1%, baseline |
| 1,000 calls | `keywords` | 37.7 µs ±1%, 1.31× slower | 28.9 µs ±2%, 1.61× slower | 37.4 µs ±2%, 1.24× slower |
| 1,000 calls | `lambda` | 40.6 µs ±2%, 1.41× slower | 29.2 µs ±1%, 1.62× slower | 42.6 µs ±1%, 1.41× slower |
| 1,000 calls | `functools.partial` | 65.1 µs ±2%, 2.27× slower | 64.6 µs ±1%, 3.59× slower | 66.1 µs ±1%, 2.19× slower |
| 1,000 calls | `wrapper with *args, **kwargs` | 141 µs ±1%, 4.90× slower | 128 µs ±2%, 7.11× slower | 159 µs ±1%, 5.27× slower |

Each run makes 1,000 calls.

## Sources

- [What's New in Python 3.11: cheaper, lazy Python frames and inlined Python calls](https://docs.python.org/3.15/whatsnew/3.11.html#faster-runtime)
- [`functools.partial`](https://docs.python.org/3.15/library/functools.html#functools.partial)

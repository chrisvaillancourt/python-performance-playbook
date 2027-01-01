# Take small function calls out of the hottest loops

Calling a small Python function for each item of a loop is expensive. Writing the same expression in the loop was @@ratio: same code in the loop, default@@ faster on the default build and @@ratio: same code in the loop, JIT@@ faster with the JIT, which can compile through the call but doesn't remove its whole cost. Passing the whole batch to a function was @@ratio: pass the whole batch@@ faster and keeps the function.

How you pass arguments matters too. Compared with positional arguments, keywords took @@ratio: keywords@@ as long and a lambda around the call @@ratio: lambda@@. A wrapper with `*args, **kwargs` took @@ratio: wrapper, positional@@ as long, and @@ratio: wrapper, keywords@@ if it is called with keywords. `functools.partial` took @@ratio: partial(clamp, low=0, high=500)@@ with keywords, and @@ratio: partial(clamp, Placeholder, 0, 500)@@ with positions.

```python
# First choice: pass the whole batch, so there is one call instead of thousands
def clamp_all(values):
    return [0 if v < 0 else 500 if v > 500 else v for v in values]


# In the one loop that matters, write the expression out
for value in values:
    total += 0 if value < 0 else 500 if value > 500 else value


# functools.Placeholder (3.14) leaves a gap for the first argument
to_range = partial(clamp, Placeholder, 0, 500)  # not partial(clamp, low=0, high=500)
```

A function that takes a batch keeps the logic in one place, and it also helps when the caller crosses a thread, process or network boundary.

## Use it when

- A profile shows a tiny function with a very large number of calls.
- A decorator that forwards `*args, **kwargs` sits on such a function. Every layer adds a call.

## Don't use it when

- The function does more than a few operations. The call is then a small share of the time.
- The loop runs hundreds of times, not millions. A call costs about @@time: (call a function − same code in the loop) / 1,000@@.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 8 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| add 1,000 clamped values | `call a function` | 34 µs ±0%, baseline | 24.4 µs ±12%, baseline | 36.1 µs ±1%, baseline |
| add 1,000 clamped values | `same code in the loop` | 22.4 µs ±0%, 1.52× faster | 13.4 µs ±1%, 1.82× faster | 24.4 µs ±0%, 1.48× faster |
| add 1,000 clamped values | `pass the whole batch to a function` | 19.8 µs ±0%, 1.71× faster | 12.2 µs ±3%, 1.99× faster | 26.2 µs ±29%, 1.38× faster |
| 1,000 calls | `positional` | 30.1 µs ±1%, baseline | 19.1 µs ±2%, baseline | 34.8 µs ±26%, baseline |
| 1,000 calls | `keywords` | 39.4 µs ±1%, 1.31× slower | 30.5 µs ±1%, 1.60× slower | 43 µs ±23%, within noise |
| 1,000 calls | `lambda` | 42.5 µs ±0%, 1.41× slower | 31 µs ±2%, 1.62× slower | 48.1 µs ±23%, within noise |
| 1,000 calls | `partial(clamp, Placeholder, 0, 500)` | 46.9 µs ±0%, 1.56× slower | 45.2 µs ±9%, 2.36× slower | 49.6 µs ±1%, 1.42× slower |
| 1,000 calls | `partial(clamp, low=0, high=500)` | 68.1 µs ±1%, 2.27× slower | 68.1 µs ±1%, 3.56× slower | 71.5 µs ±9%, 2.05× slower |
| 1,000 calls | `wrapper with *args, **kwargs, positional` | 75.8 µs ±1%, 2.52× slower | 84.3 µs ±25%, 4.41× slower | 102 µs ±24%, 2.93× slower |
| 1,000 calls | `wrapper with *args, **kwargs, keywords` | 144 µs ±1%, 4.79× slower | 134 µs ±1%, 7.02× slower | 185 µs ±23%, 5.31× slower |

Each run makes 1,000 calls.

## Sources

- [What's New in Python 3.11: cheaper, lazy Python frames and inlined Python calls](https://docs.python.org/3.15/whatsnew/3.11.html#faster-runtime)
- [`functools.partial`](https://docs.python.org/3.15/library/functools.html#functools.partial) and [`functools.Placeholder`](https://docs.python.org/3.15/library/functools.html#functools.Placeholder)

# Use NumPy from about a hundred numbers, and never loop over an array

For `x * 2 + 1`, a NumPy array lost to a list comprehension with ten numbers (@@ratio: 10 numbers, a * 2.0 + 1.0@@ slower), won with 100 (@@ratio: 100 numbers, a * 2.0 + 1.0@@ faster) and won by far with 100,000 (@@ratio: 100,000 numbers, a * 2.0 + 1.0@@ faster). With five million it fell to @@ratio: 5,000,000 numbers, a * 2.0 + 1.0@@, or @@ratio: 5,000,000 numbers, both steps with out=buffer@@ when both steps wrote into one buffer.

Two habits waste the gain. Converting a list to an array and back costs far more than the calculation: with the round trip, 1,000 numbers took @@time: 1,000 numbers, convert the list, compute, convert back@@ in place of @@time: 1,000 numbers, a * 2.0 + 1.0@@, and the list comprehension took @@time: 1,000 numbers, [x * 2.0 + 1.0 for x in xs]@@. And a Python loop over an array was @@ratio: Python loop, for x in a@@ slower than the same loop over a list, because each step creates a NumPy scalar object, and adding those is slower than adding floats.

```python
prices = np.array(rows)  # convert once, at the edge
total = (prices * 1.2 + 5).sum()  # stay in arrays

np.multiply(prices, 1.2, out=buffer)  # for millions of numbers, reuse the memory
np.add(buffer, 5, out=buffer)

for price in prices.tolist():  # if you must loop, go back to a list first
    ...
```

## Use it when

- You do the same arithmetic on hundreds of numbers or more, and they can stay in arrays from start to end.

## Don't use it when

- The collections have a few dozen numbers. Two operations cost about a microsecond before any work happens.
- The calculation depends on the previous result at each step. If NumPy has no function for it, use a list, or [compile the loop](../../functions/compile-one-loop/README.md).

NumPy 2.6 has wheels for Python 3.15 and for its free-threaded build.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10 numbers | `[x * 2 + 1 for x in xs]` | 304 ns ±2%, baseline | 258 ns ±1%, baseline | 356 ns ±1%, baseline |
| 10 numbers | `a * 2 + 1` | 1.01 µs ±2%, 3.33× slower | 1.01 µs ±1%, 3.94× slower | 1.05 µs ±1%, 2.94× slower |
| 10 numbers | `convert the list, compute, convert back` | 1.45 µs ±2%, 4.78× slower | 1.46 µs ±2%, 5.65× slower | 1.57 µs ±1%, 4.41× slower |
| 100 numbers | `[x * 2 + 1 for x in xs]` | 2.73 µs ±2%, baseline | 2.35 µs ±1%, baseline | 3.04 µs ±2%, baseline |
| 100 numbers | `a * 2 + 1` | 1.01 µs ±2%, 2.70× faster | 1 µs ±2%, 2.35× faster | 1.05 µs ±1%, 2.89× faster |
| 100 numbers | `convert the list, compute, convert back` | 3.64 µs ±2%, 1.33× slower | 3.61 µs ±2%, 1.53× slower | 4.03 µs ±1%, 1.33× slower |
| 1,000 numbers | `[x * 2 + 1 for x in xs]` | 28.5 µs ±2%, baseline | 23.4 µs ±1%, baseline | 32 µs ±2%, baseline |
| 1,000 numbers | `a * 2 + 1` | 1.35 µs ±2%, 21.11× faster | 1.36 µs ±2%, 17.18× faster | 1.23 µs ±1%, 25.97× faster |
| 1,000 numbers | `convert the list, compute, convert back` | 28.3 µs ±1%, within noise | 28 µs ±2%, 1.20× slower | 29.6 µs ±1%, 1.08× faster |
| 100,000 numbers | `[x * 2 + 1 for x in xs]` | 2.9 ms ±2%, baseline | 2.38 ms ±2%, baseline | 3.43 ms ±1%, baseline |
| 100,000 numbers | `a * 2 + 1` | 37.7 µs ±4%, 76.84× faster | 143 µs ±24%, 16.60× faster | 31.8 µs ±2%, 107.84× faster |
| 100,000 numbers | `convert the list, compute, convert back` | 3.01 ms ±2%, within noise | 2.98 ms ±2%, 1.25× slower | 2.86 ms ±1%, 1.20× faster |
| Python loop over 1,000 | `for x in xs` | 10.7 µs ±2%, baseline | 7.34 µs ±2%, baseline | 12.9 µs ±1%, baseline |
| Python loop over 1,000 | `for x in a` | 46.8 µs ±5%, 4.40× slower | 45.3 µs ±1%, 6.17× slower | 45.9 µs ±2%, 3.55× slower |
| Python loop over 1,000 | `for x in a.tolist()` | 19.2 µs ±1%, 1.80× slower | 16.1 µs ±1%, 2.20× slower | 21.6 µs ±1%, 1.67× slower |

## Sources

- [NumPy: the basics of broadcasting and vectorization](https://numpy.org/doc/stable/user/basics.broadcasting.html)
- [NumPy: thread safety](https://numpy.org/doc/stable/reference/thread_safety.html)

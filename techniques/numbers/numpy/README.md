# Use NumPy from about a hundred numbers, and never loop over an array

For `x * 2 + 1`, a NumPy array lost to a list comprehension with ten numbers (3.93× slower), won with 100 (2.33× faster) and won by far with 100,000 (about 55× faster). With five million it fell to about 22×, or about 35× when both steps wrote into one buffer.

**With the JIT on**, NumPy needed @@time of default + JIT: 100,000 numbers / a * 2.0 + 1.0@@ for 100,000 numbers in place of @@time of default: 100,000 numbers / a * 2.0 + 1.0@@. Most of the difference is memory, not calculation: the C library gives the memory of each result back to the system and has to ask for it again. In a run of [page_faults.py](page_faults.py), that took about 60 page faults for each call, and none with the JIT off. When the C library was told to keep the memory, the time fell from 156 to 64 µs, and with one buffer for both steps to 42 µs. It depends on what else a program has in memory, so measure yours.

Two habits waste the gain. Converting a list to an array and back costs far more than the calculation: with the round trip, 1,000 numbers took 28.5 µs in place of 1.15 µs, and the list comprehension took 19.6 µs. And a Python loop over an array was 4.32× slower than the same loop over a list, because each step creates a NumPy scalar object, and adding those is slower than adding floats.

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

- The collections have a few dozen numbers. Two operations cost almost a microsecond before any work happens.
- The calculation depends on the previous result at each step. If NumPy has no function for it, use a list, or [compile the loop](../../functions/compile-one-loop/README.md).

NumPy 2.6 has wheels for Python 3.15 and for its free-threaded build.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 5 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10 numbers | `[x * 2.0 + 1.0 for x in xs]` | 209 ns ±2%, baseline | 156 ns ±3%, baseline | 293 ns ±11%, baseline |
| 10 numbers | `a * 2.0 + 1.0` | 823 ns ±2%, 3.93× slower | 799 ns ±2%, 5.12× slower | 846 ns ±2%, 2.88× slower |
| 100 numbers | `[x * 2.0 + 1.0 for x in xs]` | 1.92 µs ±2%, baseline | 1.18 µs ±4%, baseline | 2.42 µs ±1%, baseline |
| 100 numbers | `a * 2.0 + 1.0` | 826 ns ±3%, 2.33× faster | 806 ns ±3%, 1.46× faster | 851 ns ±1%, 2.84× faster |
| 1,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 19.6 µs ±2%, baseline | 13.8 µs ±11%, baseline | 25.9 µs ±1%, baseline |
| 1,000 numbers | `a * 2.0 + 1.0` | 1.15 µs ±4%, 17.12× faster | 1.14 µs ±2%, 12.07× faster | 1.03 µs ±2%, 25.24× faster |
| 1,000 numbers | `convert the list, compute, convert back` | 28.5 µs ±10%, 1.45× slower | 28.1 µs ±3%, 2.03× slower | 29.7 µs ±1%, 1.14× slower |
| 100,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 2.09 ms ±3%, baseline | 1.3 ms ±4%, baseline | 2.81 ms ±1%, baseline |
| 100,000 numbers | `a * 2.0 + 1.0` | 37.7 µs ±3%, 55.50× faster | 147 µs ±25%, 8.86× faster | 34 µs ±3%, 82.39× faster |
| 5,000,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 154 ms ±1%, baseline | 123 ms ±3%, baseline | 239 ms ±4%, baseline |
| 5,000,000 numbers | `a * 2.0 + 1.0` | 6.6 ms ±7%, 23.34× faster | 5.79 ms ±5%, 21.26× faster | 4.45 ms ±5%, 53.67× faster |
| 5,000,000 numbers | `both steps with out=buffer` | 4.27 ms ±2%, 36.09× faster | 4.4 ms ±12%, 28.01× faster | 4.24 ms ±1%, 56.25× faster |
| Python loop over 1,000 | `for x in xs` | 10.7 µs ±1%, baseline | 7.45 µs ±2%, baseline | 13 µs ±1%, baseline |
| Python loop over 1,000 | `for x in a` | 46.3 µs ±1%, 4.32× slower | 45.6 µs ±4%, 6.13× slower | 45.1 µs ±2%, 3.46× slower |
| Python loop over 1,000 | `for x in a.tolist()` | 19.5 µs ±2%, 1.82× slower | 16.5 µs ±6%, 2.21× slower | 21.5 µs ±1%, 1.65× slower |

## Sources

- [NumPy: the basics of broadcasting and vectorization](https://numpy.org/doc/stable/user/basics.broadcasting.html)
- [NumPy: thread safety](https://numpy.org/doc/stable/reference/thread_safety.html)

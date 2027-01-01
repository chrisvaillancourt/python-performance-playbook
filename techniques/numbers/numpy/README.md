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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 9 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10 numbers | `[x * 2.0 + 1.0 for x in xs]` | 209 ns ±2%, baseline | 157 ns ±5%, baseline | 305 ns ±19%, baseline |
| 10 numbers | `a * 2.0 + 1.0` | 807 ns ±6%, 3.87× slower | 815 ns ±2%, 5.18× slower | 860 ns ±7%, 2.82× slower |
| 100 numbers | `[x * 2.0 + 1.0 for x in xs]` | 1.84 µs ±2%, baseline | 1.21 µs ±2%, baseline | 2.44 µs ±1%, baseline |
| 100 numbers | `a * 2.0 + 1.0` | 814 ns ±2%, 2.26× faster | 804 ns ±2%, 1.51× faster | 867 ns ±1%, 2.81× faster |
| 1,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 19.3 µs ±2%, baseline | 13.1 µs ±2%, baseline | 26.2 µs ±1%, baseline |
| 1,000 numbers | `a * 2.0 + 1.0` | 1.13 µs ±2%, 17.07× faster | 1.15 µs ±3%, 11.39× faster | 1.09 µs ±20%, 23.98× faster |
| 1,000 numbers | `convert the list, compute, convert back` | 27.4 µs ±2%, 1.42× slower | 28.1 µs ±1%, 2.14× slower | 29.8 µs ±1%, 1.14× slower |
| 100,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 2.05 ms ±4%, baseline | 1.33 ms ±9%, baseline | 2.77 ms ±1%, baseline |
| 100,000 numbers | `a * 2.0 + 1.0` | 38.3 µs ±4%, 53.58× faster | 149 µs ±26%, 8.95× faster | 32.1 µs ±1%, 86.34× faster |
| 100,000 numbers | `both steps with out=buffer` | 35.4 µs ±8%, 57.98× faster | 32.9 µs ±9%, 40.60× faster | 30.3 µs ±3%, 91.53× faster |
| 5,000,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 146 ms ±2%, baseline | 122 ms ±2%, baseline | 239 ms ±12%, baseline |
| 5,000,000 numbers | `a * 2.0 + 1.0` | 5.43 ms ±4%, 26.84× faster | 6.24 ms ±13%, 19.51× faster | 4.39 ms ±3%, 54.51× faster |
| 5,000,000 numbers | `both steps with out=buffer` | 4.21 ms ±2%, 34.59× faster | 4.54 ms ±13%, 26.85× faster | 4.32 ms ±2%, 55.36× faster |
| Python loop over 1,000 | `for x in xs` | 10.8 µs ±1%, baseline | 7.91 µs ±16%, baseline | 13.1 µs ±1%, baseline |
| Python loop over 1,000 | `for x in a` | 46.4 µs ±1%, 4.31× slower | 49 µs ±21%, 6.19× slower | 46.7 µs ±5%, 3.57× slower |
| Python loop over 1,000 | `for x in a.tolist()` | 19.8 µs ±2%, 1.84× slower | 16.9 µs ±10%, 2.13× slower | 21.8 µs ±1%, 1.67× slower |

## Sources

- [NumPy: the basics of broadcasting and vectorization](https://numpy.org/doc/stable/user/basics.broadcasting.html)
- [NumPy: thread safety](https://numpy.org/doc/stable/reference/thread_safety.html)

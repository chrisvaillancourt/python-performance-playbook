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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 13 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 10 numbers | `[x * 2.0 + 1.0 for x in xs]` | 220 ns ±7%, baseline | 158 ns ±2%, baseline | 293 ns ±4%, baseline |
| 10 numbers | `a * 2.0 + 1.0` | 896 ns ±21%, 4.08× slower | 890 ns ±18%, 5.64× slower | 859 ns ±2%, 2.93× slower |
| 100 numbers | `[x * 2.0 + 1.0 for x in xs]` | 1.96 µs ±3%, baseline | 1.23 µs ±4%, baseline | 2.5 µs ±4%, baseline |
| 100 numbers | `a * 2.0 + 1.0` | 840 ns ±2%, 2.34× faster | 820 ns ±2%, 1.51× faster | 869 ns ±1%, 2.88× faster |
| 1,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 20.1 µs ±1%, baseline | 13.7 µs ±8%, baseline | 26.4 µs ±3%, baseline |
| 1,000 numbers | `a * 2.0 + 1.0` | 1.18 µs ±2%, 16.98× faster | 1.19 µs ±9%, 11.56× faster | 1.04 µs ±6%, 25.33× faster |
| 1,000 numbers | `convert the list, compute, convert back` | 28.5 µs ±1%, 1.42× slower | 30 µs ±17%, 2.19× slower | 32.3 µs ±18%, within noise |
| 100,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 2.11 ms ±3%, baseline | 1.35 ms ±10%, baseline | 2.85 ms ±5%, baseline |
| 100,000 numbers | `a * 2.0 + 1.0` | 38.5 µs ±4%, 54.84× faster | 155 µs ±27%, 8.74× faster | 32.2 µs ±2%, 88.42× faster |
| 5,000,000 numbers | `[x * 2.0 + 1.0 for x in xs]` | 148 ms ±1%, baseline | 121 ms ±3%, baseline | 236 ms ±7%, baseline |
| 5,000,000 numbers | `a * 2.0 + 1.0` | 6.87 ms ±9%, 21.59× faster | 7.44 ms ±10%, 16.31× faster | 4.5 ms ±6%, 52.55× faster |
| 5,000,000 numbers | `both steps with out=buffer` | 4.27 ms ±2%, 34.74× faster | 4.44 ms ±10%, 27.34× faster | 4.28 ms ±2%, 55.17× faster |
| Python loop over 1,000 | `for x in xs` | 11 µs ±4%, baseline | 7.74 µs ±8%, baseline | 15.1 µs ±27%, baseline |
| Python loop over 1,000 | `for x in a` | 50.1 µs ±18%, 4.53× slower | 47.2 µs ±11%, 6.09× slower | 51.2 µs ±23%, 3.38× slower |
| Python loop over 1,000 | `for x in a.tolist()` | 19.8 µs ±1%, 1.79× slower | 16.6 µs ±9%, 2.15× slower | 23.3 µs ±21%, within noise |

## Sources

- [NumPy: the basics of broadcasting and vectorization](https://numpy.org/doc/stable/user/basics.broadcasting.html)
- [NumPy: thread safety](https://numpy.org/doc/stable/reference/thread_safety.html)

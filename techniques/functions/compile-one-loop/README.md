# Compile the one loop that is still too slow

Look for a package first. The example in this note is the edit distance of two texts, and for that problem the answer is [rapidfuzz](https://pypi.org/project/rapidfuzz/). It was @@ratio: rapidfuzz against plain Python, tuned@@ faster than the better of two Python versions here, and @@ratio: rapidfuzz against the fastest compiled loop@@ faster than the best loop that we compiled, because it uses a better algorithm. The rest is for loops that no package has.

Then rewrite the loop in plain Python. Keeping one row in place of two and comparing in place of calling `min` made it @@ratio: plain Python, tuned@@ faster. Compiling the original with Cython gave @@ratio: Cython, unchanged@@.

Then compile it with C types. Against that better Python version, typed Cython was @@ratio: Cython, typed against tuned@@ faster, C @@ratio: C with cffi against tuned@@ and Numba @@ratio: Numba against tuned@@. A loop over 10,000 numbers ran @@ratio: Cython, typed, prices@@ faster in Cython and @@ratio: Numba, prices@@ in Numba. mypyc gave far less: @@ratio: mypyc, unchanged, prices@@ for the numbers without a change to the code, and @@ratio: mypyc, typed against tuned@@ for the text with its native integers.

| Tool | What it needs | What you write | Free-threaded 3.15 |
|---|---|---|---|
| [NumPy](../../numbers/numpy/README.md) | A package | Expressions on whole arrays | Works |
| Numba | A package. It compiles while the program runs: 0.2 to 0.3 s for each function in [first_call.py](first_call.py) | Python on arrays and numbers | No wheel yet |
| mypyc | A build step and a C compiler | Annotated Python that also runs uncompiled | Works |
| Cython | A build step and a C compiler | Python with C types | Works, but the module must declare it |
| C with cffi or ctypes | A build step and a C compiler | C. You manage the memory | Works |

**Which one?**

- NumPy, if the loop can be written as operations on whole arrays.
- Numba, for a loop over numbers in arrays, if your users can install it. It was the fastest of these tools here, with the least work. Numba 0.68 needs NumPy below 2.6.
- Cython, for text, for free-threaded Python, or if you ship a package anyway.
- mypyc, if the slow code is typed Python in many functions and classes. That is what it is made for (mypy itself is compiled with it), and it isn't measured here.
- cffi, if the C code exists already. Prefer it to ctypes for functions that you call often.

An extension that doesn't declare support for free threading turns the GIL back on for the whole program. Cython doesn't declare it by itself. A module compiled without the directive below did that here, while mypyc and cffi modules didn't.

```cython
# cython: freethreading_compatible=True
```

## Use it when

- A profile still points at one small loop, and neither a better algorithm, the standard library, NumPy nor another package solves it.
- The loop does a lot of work in each call. Calling into compiled code has a price of its own. A function that only compares three numbers got @@ratio: C with cffi, tiny function@@ slower with cffi and @@ratio: C with ctypes, tiny function@@ slower with ctypes. Move the loop into the compiled code, not the function that the loop calls.

## Don't use it when

- The time is spread over many functions. Then there is no one loop to compile.
- The data has to be converted for each call. Turning a list into an array took more time than the loop: the typed Cython version fell from @@ratio: Cython, typed, prices@@ to @@ratio: Cython, typed, from a list@@ faster.
- You can't build wheels for every platform you support, and your users have no compiler.
- The input can be empty or wrong and nothing checks it. C, Numba, and Cython with `boundscheck=False` read whatever lies in memory where Python raises `IndexError`, and their integers wrap around without an error. For an empty array, the Numba loop here returns 0.0 where plain Python raises. Test with `numba.njit(boundscheck=True)`, and with Cython's check on.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| edit distance, two 150-letter words | `plain Python` | 1.76 ms ±1%, baseline | 1.43 ms ±5%, baseline | 1.89 ms ±0%, baseline |
| edit distance, two 150-letter words | `plain Python, tuned` | 1.02 ms ±0%, 1.73× faster | 631 µs ±1%, 2.26× faster | 1.12 ms ±0%, 1.68× faster |
| edit distance, two 150-letter words | `mypyc, unchanged` | 1.65 ms ±1%, 1.07× faster | 1.65 ms ±1%, 1.15× slower | 2.1 ms ±1%, 1.11× slower |
| edit distance, two 150-letter words | `mypyc, typed` | 252 µs ±1%, 6.99× faster | 251 µs ±1%, 5.67× faster | 490 µs ±1%, 3.86× faster |
| edit distance, two 150-letter words | `Cython, unchanged` | 1.06 ms ±1%, 1.65× faster | 1.06 ms ±0%, 1.34× faster | 1.29 ms ±3%, 1.47× faster |
| edit distance, two 150-letter words | `Cython, typed` | 23.3 µs ±0%, 75.59× faster | 23.3 µs ±0%, 61.29× faster | 24 µs ±11%, 78.85× faster |
| edit distance, two 150-letter words | `Numba` | 18.3 µs ±0%, 96.08× faster | 18.3 µs ±1%, 77.81× faster | not available |
| edit distance, two 150-letter words | `C with cffi` | 19.1 µs ±1%, 92.12× faster | 19.1 µs ±0%, 74.67× faster | 19.1 µs ±0%, 99.12× faster |
| edit distance, two 150-letter words | `C with ctypes` | 19.6 µs ±6%, 89.58× faster | 19.5 µs ±1%, 72.95× faster | 19.6 µs ±1%, 96.46× faster |
| largest drop in 10,000 prices | `plain Python` | 158 µs ±1%, baseline | 94.2 µs ±4%, baseline | 198 µs ±0%, baseline |
| largest drop in 10,000 prices | `mypyc, unchanged` | 24.2 µs ±1%, 6.55× faster | 24.4 µs ±1%, 3.86× faster | 38.3 µs ±2%, 5.16× faster |
| largest drop in 10,000 prices | `Cython, unchanged` | 23.7 µs ±0%, 6.68× faster | 23.8 µs ±1%, 3.95× faster | 48.4 µs ±4%, 4.08× faster |
| largest drop in 10,000 prices | `Cython, typed` | 13 µs ±1%, 12.15× faster | 13.2 µs ±2%, 7.14× faster | 13.1 µs ±1%, 15.11× faster |
| largest drop in 10,000 prices | `Cython, typed, from a list` | 118 µs ±0%, 1.34× faster | 119 µs ±6%, 1.27× slower | 127 µs ±0%, 1.56× faster |
| largest drop in 10,000 prices | `NumPy` | 43.5 µs ±3%, 3.65× faster | 44.2 µs ±2%, 2.13× faster | 42.9 µs ±1%, 4.61× faster |
| largest drop in 10,000 prices | `NumPy, from a list` | 232 µs ±1%, 1.47× slower | 233 µs ±1%, 2.47× slower | 243 µs ±1%, 1.23× slower |
| largest drop in 10,000 prices | `Numba` | 6.16 µs ±0%, 25.74× faster | 6.15 µs ±0%, 15.31× faster | not available |
| largest drop in 10,000 prices | `C with cffi` | 13.3 µs ±0%, 11.94× faster | 13.3 µs ±0%, 7.10× faster | 13.3 µs ±0%, 14.90× faster |
| largest drop in 10,000 prices | `C with ctypes` | 13.4 µs ±0%, 11.78× faster | 13.4 µs ±0%, 7.01× faster | 13.4 µs ±0%, 14.73× faster |
| 1,000 calls of a tiny function | `plain Python` | 34.5 µs ±12%, baseline | 24.9 µs ±0%, baseline | 37.9 µs ±12%, baseline |
| 1,000 calls of a tiny function | `plain Python, written inline` | 22.6 µs ±1%, 1.52× faster | 15.1 µs ±0%, 1.64× faster | 25.2 µs ±2%, 1.50× faster |
| 1,000 calls of a tiny function | `mypyc, unchanged` | 34.7 µs ±16%, within noise | 26.1 µs ±0%, 1.05× slower | 38.1 µs ±18%, within noise |
| 1,000 calls of a tiny function | `Cython, typed` | 28.4 µs ±1%, 1.21× faster | 25.1 µs ±1%, within noise | 35.3 µs ±12%, within noise |
| 1,000 calls of a tiny function | `Numba` | 111 µs ±1%, 3.21× slower | 106 µs ±0%, 4.28× slower | not available |
| 1,000 calls of a tiny function | `C with cffi` | 99.2 µs ±11%, 2.88× slower | 91.8 µs ±0%, 3.69× slower | 69.2 µs ±3%, 1.83× slower |
| 1,000 calls of a tiny function | `C with ctypes` | 464 µs ±0%, 13.46× slower | 461 µs ±0%, 18.55× slower | 477 µs ±0%, 12.60× slower |

"Unchanged" compiles [kernels.py](kernels.py) as it is, and "typed" is [typed_cython.pyx](typed_cython.pyx) or [typed_mypyc.py](typed_mypyc.py). The typed text loops also keep one row, so compare them with "plain Python, tuned". The numbers are in an `array` or a NumPy array unless the row says otherwise, except for plain Python and mypyc, which use a list. [build.py](build.py) compiles everything with gcc 13, with `-O2`, or `-O3` for mypyc, which is its default. It takes 2 to 4 seconds for each Cython and mypyc module and half a second for cffi. `-O3 -march=native` didn't make the C loops faster in [first_call.py](first_call.py). Building, importing and Numba's compilation are left out of the times.

The Cython row for unchanged code on the free-threaded build ran with the GIL on, for the reason above.

## Sources

- [Cython: free threading](https://docs.cython.org/en/latest/src/userguide/freethreading.html)
- [mypyc: native integers](https://mypyc.readthedocs.io/en/latest/int_operations.html), and [free threading](https://mypyc.readthedocs.io/en/latest/differences_from_python.html#free-threading)
- [CFFI: overview](https://cffi.readthedocs.io/en/stable/overview.html), where the faster API mode used here is explained
- [rapidfuzz: changelog](https://github.com/rapidfuzz/RapidFuzz/blob/main/CHANGELOG.rst), on its bit-parallel algorithm
- [Numba: version support](https://numba.readthedocs.io/en/stable/user/installing.html#version-support-information)

These sites were blocked where the note was written. The claims were checked against the documentation in the source packages on PyPI.

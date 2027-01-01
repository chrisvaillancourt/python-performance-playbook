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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 17 of 49 timings vary by more than 10%. In some free-threaded rows, an extension turned the GIL back on.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| edit distance, two 150-letter words | `plain Python` | 1.78 ms ±5%, baseline | 1.43 ms ±1%, baseline | 2.03 ms ±14%, baseline |
| edit distance, two 150-letter words | `plain Python, tuned` | 1.02 ms ±1%, 1.75× faster | 658 µs ±11%, 2.18× faster | 1.27 ms ±26%, 1.60× faster |
| edit distance, two 150-letter words | `rapidfuzz, a package` | 1.83 µs ±0%, 977.68× faster | 1.87 µs ±9%, 766.55× faster | 1.88 µs ±10%, 1079.29× faster |
| edit distance, two 150-letter words | `mypyc, typed` | 254 µs ±1%, 7.03× faster | 281 µs ±19%, 5.10× faster | 498 µs ±2%, 4.07× faster |
| edit distance, two 150-letter words | `Cython, unchanged` | 1.07 ms ±1%, 1.66× faster | 1.09 ms ±5%, 1.31× faster | 1.45 ms ±19%, 1.40× faster |
| edit distance, two 150-letter words | `Cython, typed` | 23.7 µs ±4%, 75.35× faster | 23.8 µs ±5%, 60.20× faster | 23.8 µs ±1%, 85.25× faster |
| edit distance, two 150-letter words | `Numba` | 20.7 µs ±2%, 86.14× faster | 22.7 µs ±17%, 63.15× faster | not available |
| edit distance, two 150-letter words | `C with cffi` | 21.3 µs ±21%, 83.95× faster | 19.9 µs ±9%, 71.85× faster | 20.2 µs ±11%, 100.41× faster |
| largest drop in 10,000 prices | `plain Python` | 161 µs ±3%, baseline | 95.8 µs ±15%, baseline | 210 µs ±18%, baseline |
| largest drop in 10,000 prices | `mypyc, unchanged` | 26.2 µs ±15%, 6.15× faster | 25.3 µs ±14%, 3.78× faster | 43.8 µs ±22%, 4.79× faster |
| largest drop in 10,000 prices | `Cython, typed` | 13.2 µs ±1%, 12.19× faster | 13.1 µs ±0%, 7.30× faster | 13.5 µs ±2%, 15.59× faster |
| largest drop in 10,000 prices | `Cython, typed, from a list` | 120 µs ±4%, 1.34× faster | 121 µs ±9%, within noise | 140 µs ±17%, 1.50× faster |
| largest drop in 10,000 prices | `NumPy` | 44.8 µs ±2%, 3.59× faster | 45.3 µs ±4%, 2.11× faster | 44.3 µs ±5%, 4.74× faster |
| largest drop in 10,000 prices | `Numba` | 6.23 µs ±2%, 25.83× faster | 6.27 µs ±4%, 15.28× faster | not available |
| 1,000 calls of a tiny function | `plain Python` | 33.7 µs ±1%, baseline | 25.3 µs ±3%, baseline | 39.2 µs ±10%, baseline |
| 1,000 calls of a tiny function | `C with cffi` | 103 µs ±18%, 3.05× slower | 94.8 µs ±4%, 3.75× slower | 77.3 µs ±19%, 1.97× slower |
| 1,000 calls of a tiny function | `C with ctypes` | 480 µs ±6%, 14.24× slower | 474 µs ±3%, 18.73× slower | 497 µs ±13%, 12.69× slower |

"Unchanged" compiles [kernels.py](kernels.py) as it is, and "typed" is [typed_cython.pyx](typed_cython.pyx) or [typed_mypyc.py](typed_mypyc.py). The typed text loops also keep one row, so compare them with "plain Python, tuned". The numbers are in an `array` or a NumPy array unless the row says otherwise, except for plain Python and mypyc, which use a list. [build.py](build.py) compiles everything with gcc 13, with `-O2`, or `-O3` for mypyc, which is its default. It takes 2 to 4 seconds for each Cython and mypyc module and half a second for cffi. `-O3 -march=native` didn't make the C loops faster in [first_call.py](first_call.py). Building, importing and Numba's compilation are left out of the times.

The Cython row for unchanged code on the free-threaded build ran with the GIL on, for the reason above.

## Sources

- [Cython: free threading](https://docs.cython.org/en/latest/src/userguide/freethreading.html)
- [mypyc: native integers](https://mypyc.readthedocs.io/en/latest/int_operations.html), and [free threading](https://mypyc.readthedocs.io/en/latest/differences_from_python.html#free-threading)
- [CFFI: overview](https://cffi.readthedocs.io/en/stable/overview.html), where the faster API mode used here is explained
- [rapidfuzz: changelog](https://github.com/rapidfuzz/RapidFuzz/blob/main/CHANGELOG.rst), on its bit-parallel algorithm
- [Numba: version support](https://numba.readthedocs.io/en/stable/user/installing.html#version-support-information)

These sites were blocked where the note was written. The claims were checked against the documentation in the source packages on PyPI.

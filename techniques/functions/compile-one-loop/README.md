# Compile the one loop that is still too slow

Look for a package first. The example in this note is the edit distance of two texts, and for that problem the answer is [rapidfuzz](https://pypi.org/project/rapidfuzz/). It was about 560× faster than the better of two Python versions here, and about 10× faster than the best loop that we compiled, because it uses a better algorithm. The rest is for loops that no package has.

Then rewrite the loop in plain Python. Keeping one row in place of two and comparing in place of calling `min` made it @@ratio, default: edit distance, two 150-letter words / plain Python, tuned@@ faster. Compiling the original with Cython gave about as much, @@ratio, default: edit distance, two 150-letter words / Cython, unchanged@@.

Then compile it with C types. Against that better Python version, typed Cython was about 44× faster, C about 50× and Numba @@time of `plain Python, tuned` / time, default: edit distance, two 150-letter words / Numba@@. A loop over 10,000 numbers ran about 12× faster in Cython and @@ratio, default: largest drop in 10,000 prices / Numba@@ in Numba. mypyc gave less: @@ratio, default: largest drop in 10,000 prices / mypyc, unchanged@@ for the numbers without a change to the code, and about 4× for the text with its native integers.

| Tool | What it needs | What you write | Free-threaded 3.15 |
|---|---|---|---|
| [NumPy](../../numbers/numpy/README.md) | A package | Expressions on whole arrays | Works |
| Numba | A package. It compiles while the program runs: 0.2 to 0.3 s for each function in [first_call.py](first_call.py) | Python on arrays and numbers | No wheel yet |
| mypyc | A build step and a C compiler | Annotated Python that also runs uncompiled | Works |
| Cython | A build step and a C compiler | Python with C types | Works, but the module must declare it |
| C with cffi or ctypes | A build step and a C compiler | C. You manage the memory | Works |

**Which one?**

- NumPy, if the loop can be written as operations on whole arrays.
- Numba, for a loop over numbers in arrays, if your users can install it. It needed the least work here. It was nearly twice as fast as Cython for the numbers, but slower than Cython and C for the text. Numba 0.68 needs NumPy below 2.6.
- Cython, for text, for free-threaded Python, or if you ship a package anyway.
- mypyc, if the slow code is typed Python in many functions and classes. That is what it is made for (mypy itself is compiled with it), and it isn't measured here.
- cffi, if the C code exists already. Prefer it to ctypes for functions that you call often.

An extension that doesn't declare support for free threading turns the GIL back on for the whole program. Cython doesn't declare it by itself. A module compiled without the directive below did that here, while mypyc and cffi modules didn't.

```cython
# cython: freethreading_compatible=True
```

## Use it when

- A profile still points at one small loop, and neither a better algorithm, the standard library, NumPy nor another package solves it.
- The loop does a lot of work in each call. Calling into compiled code has a price of its own. A function that only compares three numbers got about 3× slower with cffi and about 14× slower with ctypes. Move the loop into the compiled code, not the function that the loop calls.

## Don't use it when

- The time is spread over many functions. Then there is no one loop to compile.
- The data has to be converted for each call. Turning a list into an array took more time than the loop: the typed Cython version was then only @@ratio, default: largest drop in 10,000 prices / Cython, typed, from a list@@ faster than plain Python, not 12×.
- You can't build wheels for every platform you support, and your users have no compiler.
- The input can be empty or wrong and nothing checks it. C, Numba, and Cython with `boundscheck=False` read whatever lies in memory where Python raises `IndexError`, and their integers wrap around without an error. For an empty array, the Numba loop here returns 0.0 where plain Python raises. Test with `numba.njit(boundscheck=True)`, and with Cython's check on.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 49 timings varies by more than 10%. In some free-threaded rows, an extension turned the GIL back on.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| edit distance, two 150-letter words | `plain Python` | 1.76 ms ±1%, baseline | 1.41 ms ±0%, baseline | 1.92 ms ±1%, baseline |
| edit distance, two 150-letter words | `plain Python, tuned` | 1.02 ms ±1%, 1.73× faster | 627 µs ±1%, 2.25× faster | 1.13 ms ±0%, 1.70× faster |
| edit distance, two 150-letter words | `rapidfuzz, a package` | 1.82 µs ±1%, 968.79× faster | 1.81 µs ±1%, 778.98× faster | 1.81 µs ±1%, 1061.96× faster |
| edit distance, two 150-letter words | `mypyc, typed` | 252 µs ±0%, 6.99× faster | 252 µs ±1%, 5.60× faster | 491 µs ±1%, 3.92× faster |
| edit distance, two 150-letter words | `Cython, unchanged` | 1.07 ms ±1%, 1.64× faster | 1.06 ms ±1%, 1.33× faster | 1.28 ms ±2%, 1.50× faster |
| edit distance, two 150-letter words | `Cython, typed` | 23.4 µs ±1%, 75.31× faster | 23.3 µs ±1%, 60.65× faster | 23.8 µs ±6%, 80.75× faster |
| edit distance, two 150-letter words | `Numba` | 20.5 µs ±1%, 86.19× faster | 20.6 µs ±5%, 68.65× faster | not available |
| edit distance, two 150-letter words | `C with cffi` | 18.9 µs ±1%, 93.45× faster | 18.9 µs ±2%, 74.72× faster | 19.1 µs ±1%, 100.68× faster |
| largest drop in 10,000 prices | `plain Python` | 157 µs ±1%, baseline | 90.9 µs ±2%, baseline | 198 µs ±0%, baseline |
| largest drop in 10,000 prices | `mypyc, unchanged` | 24.2 µs ±1%, 6.51× faster | 24.4 µs ±5%, 3.72× faster | 37.9 µs ±1%, 5.22× faster |
| largest drop in 10,000 prices | `Cython, typed` | 13.1 µs ±1%, 12.05× faster | 13 µs ±1%, 7.01× faster | 13 µs ±1%, 15.19× faster |
| largest drop in 10,000 prices | `Cython, typed, from a list` | 119 µs ±4%, 1.32× faster | 118 µs ±2%, 1.29× slower | 126 µs ±1%, 1.57× faster |
| largest drop in 10,000 prices | `NumPy` | 44.5 µs ±2%, 3.54× faster | 45.1 µs ±5%, 2.01× faster | 43 µs ±0%, 4.61× faster |
| largest drop in 10,000 prices | `Numba` | 6.18 µs ±1%, 25.48× faster | 6.32 µs ±11%, 14.39× faster | not available |
| 1,000 calls of a tiny function | `plain Python` | 33.6 µs ±0%, baseline | 25 µs ±1%, baseline | 36.3 µs ±1%, baseline |
| 1,000 calls of a tiny function | `C with cffi` | 96.3 µs ±1%, 2.87× slower | 92.2 µs ±1%, 3.69× slower | 68.7 µs ±1%, 1.89× slower |
| 1,000 calls of a tiny function | `C with ctypes` | 467 µs ±0%, 13.91× slower | 462 µs ±0%, 18.53× slower | 482 µs ±6%, 13.27× slower |

Each call works on other data, 20 pairs of words or 20 series of prices in turn. The processor learns the branches of data that comes again and again: in [earlier runs](../../../runs/functions/compile-one-loop.jsonl) with a single pair of words, Numba took only 20.5 µs.

"Unchanged" compiles [kernels.py](kernels.py) as it is, and "typed" is [typed_cython.pyx](typed_cython.pyx) or [typed_mypyc.py](typed_mypyc.py). The typed text loops also keep one row, so compare them with "plain Python, tuned". The numbers are in an `array` or a NumPy array unless the row says otherwise, except for plain Python and mypyc, which use a list. [build.py](build.py) compiles everything with gcc 13, with `-O2`, or `-O3` for mypyc, which is its default. It takes 2 to 4 seconds for each Cython and mypyc module and half a second for cffi. `-O3 -march=native` didn't make the C loops faster in [first_call.py](first_call.py). Building, importing and Numba's compilation are left out of the times.

The Cython row for unchanged code on the free-threaded build ran with the GIL on, for the reason above.

## Sources

- [Cython: free threading](https://docs.cython.org/en/latest/src/userguide/freethreading.html)
- [mypyc: native integers](https://mypyc.readthedocs.io/en/latest/int_operations.html), and [free threading](https://mypyc.readthedocs.io/en/latest/differences_from_python.html#free-threading)
- [CFFI: overview](https://cffi.readthedocs.io/en/stable/overview.html), where the faster API mode used here is explained
- [rapidfuzz: changelog](https://github.com/rapidfuzz/RapidFuzz/blob/main/CHANGELOG.rst), on its bit-parallel algorithm
- [Numba: version support](https://numba.readthedocs.io/en/stable/user/installing.html#version-support-information)

These sites were blocked where the note was written. The claims were checked against the documentation in the source packages on PyPI.

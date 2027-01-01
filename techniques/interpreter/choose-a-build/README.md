# Choose a build: default, JIT or free-threaded

CPython 3.15 comes in two builds. The default one can contain a JIT that is switched off, and does so in the builds that uv installs and in the installers from python.org. Start with the default build and leave the JIT off. In the small loops below it looks good: it ran loops over floats, integers, attributes and method calls in 65–72% of the default build's time. But small loops are its best case. With [real libraries](../jit-real-programs/README.md) it lost about as often as it won, and [large amounts of hot code](../jit-slowdowns/README.md) make it slow. Turn it on only for a program that you have measured with it.

The JIT did nothing for code that already spends its time in C, and it made a generator expression slower (49.8 µs against 42.9 µs). On one thread, the free-threaded build took 1.08 to 1.43 times as long as the default build of 3.15, except in the C-heavy case. It pays off only when [several threads do CPU work](../../concurrency/free-threaded-scaling/README.md).

```sh
PYTHON_JIT=1 python app.py                                     # turn the JIT on
python -c "import sys; print(sys._jit.is_available())"         # was it built in?
uv run -p 3.15t app.py                                         # free-threaded build
python -c "import sys; print(sys._is_gil_enabled())"           # did an extension turn the GIL back on?
```

Moving from 3.14 to 3.15 without the JIT changes little for plain Python code: float arithmetic was 1.13× faster and object creation 1.11×, and the rest was within about 6%.

## Use it when

- JIT: a long-running process spends its time in a few Python loops, not in C extensions or waiting, and your own measurement shows a gain. Let it run for at least ten seconds, because a short test shows only part of a loss.
- Free-threaded: the work is CPU-bound Python, it splits into threads that need the same large data, and your extension modules support it. Even reading the same floats or strings can make four threads slower than one, so check first [what threads can share](../../concurrency/sharing-objects/README.md). For small, independent tasks, [processes or interpreters](../../concurrency/worker-pools/README.md) on the default build are about as fast.

## Don't use it when

- JIT: the program is a short command. Code has to run many times before the JIT compiles it.
- JIT: the time is spread over many functions, as in compilers and document converters.
- JIT: you can't measure it on your own workload. The release notes call it experimental and report anything from a 15% slowdown to a speedup of over 100%, with a mean of 7–8% on x86-64 Linux.
- Free-threaded: the program uses one thread, or its threads mostly wait for the network. It gains nothing and pays the single-thread cost.

## Results

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | 3.14 | default | default + JIT | free-threaded |
|---|---|---|---|---|
| `float arithmetic` | 56.7 µs ±1%, baseline | 50.2 µs ±3%, 1.13× faster | 33.3 µs ±2%, 1.70× faster | 72 µs ±2%, 1.27× slower |
| `integer arithmetic` | 55.7 µs ±1%, baseline | 53.2 µs ±2%, 1.05× faster | 38 µs ±2%, 1.47× faster | 62.2 µs ±3%, 1.12× slower |
| `attribute reads` | 21 µs ±1%, baseline | 20.1 µs ±1%, 1.04× faster | 13 µs ±3%, 1.61× faster | 26.3 µs ±2%, 1.26× slower |
| `method calls` | 47.5 µs ±1%, baseline | 45.5 µs ±1%, 1.04× faster | 32.8 µs ±1%, 1.45× faster | 54.3 µs ±2%, 1.14× slower |
| `object creation` | 60.9 µs ±2%, baseline | 54.7 µs ±2%, 1.11× faster | 53.3 µs ±2%, 1.14× faster | 71.5 µs ±2%, 1.18× slower |
| `generator expression` | 45.3 µs ±2%, baseline | 42.9 µs ±2%, 1.06× faster | 49.8 µs ±2%, 1.10× slower | 48.6 µs ±2%, 1.07× slower |
| `recursion` | 63.6 µs ±2%, baseline | 62.6 µs ±1%, within noise | 50.4 µs ±2%, 1.26× faster | 67.7 µs ±1%, 1.06× slower |
| `dict updates` | 64.9 µs ±2%, baseline | 66.1 µs ±3%, within noise | 52.9 µs ±3%, 1.23× faster | 84.2 µs ±2%, 1.30× slower |
| `regex and Counter` | 60 µs ±3%, baseline | 58.6 µs ±3%, within noise | 59.9 µs ±3%, within noise | 61.4 µs ±3%, within noise |

Every column is compared with 3.14, so read the times to compare the 3.15 builds with each other. This machine is an x86-64 VM. The release notes report larger JIT gains on AArch64 macOS.

## Sources

- [What's New in Python 3.15: Upgraded experimental JIT compiler](https://docs.python.org/3.15/whatsnew/3.15.html#upgraded-experimental-jit-compiler)
- [Python support for free threading: single-threaded performance](https://docs.python.org/3.15/howto/free-threading-python.html#single-threaded-performance)
- [`PYTHON_JIT`](https://docs.python.org/3.15/using/cmdline.html#envvar-PYTHON_JIT)

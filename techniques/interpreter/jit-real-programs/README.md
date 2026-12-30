# Measure the JIT on your own program, and for longer than a second

`PYTHON_JIT=1` is no safe way to make a program faster. In fifteen jobs with fourteen pure Python libraries, six ran slower with the JIT, by 1.10× to 1.32×. Five ran faster, by 1.03× to 1.27×, and four were within noise. Small benchmarks don't show this, because one hot loop is the JIT's best case.

```sh
PYTHON_JIT=0 python app.py    # compare these two on the real work,
PYTHON_JIT=1 python app.py    # and let each run for at least ten seconds
```

A short test is misleading, because the slow cases get worse while the program runs. sqlglot reached 0.91× of the default speed in its first two seconds and 0.78× after ten. None of the slow ones ever caught up. The JIT keeps compiling for many seconds, and the program has to run through more and more machine code. `pyperf` with its defaults starts a fresh process for every few timings, and showed about half of the slowdown of sqlglot in one check: 0.90×.

What to look at in your own program:

- **The profile.** Count the functions that make up 80% of the time, in the functions themselves. In the second table below, the six libraries that got faster needed one to five. Of the seven jobs that needed ten or more, six got slower. The exception is chess, which needs only five and got slower, but its code is large. See [why much hot code is slow](../jit-slowdowns/README.md).
- **The size of the JIT's code.** The jobs that got slower ended with 3.3 to 6.0 MiB of machine code, except networkx. The ones that got faster ended with 0.3 to 2.0 MiB. The `jit_code_size` function in [that note](../jit-slowdowns/README.md) reads it from a live process.
- **`d[key]` in the hottest loop.** That operation is slower with the JIT. networkx is slow with only two hot functions and little machine code, because its loops consist of such lookups.

The input matters as much as the library. markdown-it-py got faster on a page of nothing but paragraphs and slower on a varied one, which uses more of its code. So these signs tell you what to expect, and only the timing of your own program decides.

## Use it when

- The program runs for a long time in a small amount of hot Python code, and you have measured that it gets faster.

## Don't use it when

- The time is spread over ten functions or more, as in compilers, parsers with a function for every rule and document converters.
- You can't test it. The JIT is still experimental in 3.15. A proposal to turn it into a supported feature, [PEP 836](https://peps.python.org/pep-0836/), was withdrawn in October 2026.
- Most of the time is spent in C code or waiting. Then it does nothing.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | default | default + JIT |
|---|---|---|
| `chess: count positions` | 6.81 ms ±1%, baseline | 7.5 ms ±1%, 1.10× slower |
| `docutils: page to HTML` | 5.77 ms ±9%, baseline | 6.42 ms ±8%, within noise |
| `html5lib: parse a page` | 2.71 ms ±6%, baseline | 2.82 ms ±9%, within noise |
| `lark: parse JSON` | 2.19 ms ±1%, baseline | 2.07 ms ±11%, within noise |
| `markdown-it-py: a varied page` | 1.05 ms ±0%, baseline | 1.33 ms ±4%, 1.26× slower |
| `markdown-it-py: only paragraphs` | 2.68 ms ±5%, baseline | 2.17 ms ±4%, 1.24× faster |
| `networkx: centrality` | 3.53 ms ±2%, baseline | 4.66 ms ±23%, 1.32× slower |
| `pyaes: encrypt 1 KiB` | 1 ms ±0%, baseline | 948 µs ±3%, 1.06× faster |
| `pycparser: parse C` | 2.76 ms ±4%, baseline | 3.38 ms ±9%, 1.22× slower |
| `pygments: highlight` | 4.03 ms ±1%, baseline | 3.9 ms ±1%, 1.03× faster |
| `segno: make a QR code` | 1.73 ms ±0%, baseline | 1.36 ms ±1%, 1.27× faster |
| `simpy: simulate a queue` | 2.55 ms ±3%, baseline | 2.44 ms ±4%, within noise |
| `sqlglot: translate SQL` | 2 ms ±10%, baseline | 2.37 ms ±1%, 1.18× slower |
| `sympy: expand and factor` | 13.1 ms ±2%, baseline | 15 ms ±1%, 1.15× slower |
| `tinycss2: parse CSS` | 2.43 ms ±3%, baseline | 2.12 ms ±4%, 1.15× faster |

Each process ran its job for five seconds before the timing started. With the JIT, some rows also vary more from one process to the next. The benchmark checks that no compiled extension from a package was loaded, so all of this is plain Python and the standard library.

From the start of the process, as printed by [warmup.py](warmup.py) for runs of ten seconds:

| Job | First 2 seconds | Last quarter | JIT caught up after | Machine code | Functions |
|---|---|---|---|---|---|
| chess: count positions | 0.93× | 0.92× | never | 4.0 MiB | 5 |
| docutils: page to HTML | 0.93× | 0.85× | never | 3.4 MiB | 45 |
| html5lib: parse a page | 0.99× | 0.96× | never | 3.5 MiB | 10 |
| lark: parse JSON | 1.09× | 1.12× | 0.2 s | 0.5 MiB | 3 |
| markdown-it-py: a varied page | 0.88× | 0.80× | never | 4.5 MiB | 30 |
| markdown-it-py: only paragraphs | 1.18× | 1.25× | 0.2 s | 2.0 MiB | 18 |
| networkx: centrality | 0.82× | 0.82× | never | 0.5 MiB | 2 |
| pyaes: encrypt 1 KiB | 1.07× | 1.08× | 0.0 s | 0.4 MiB | 1 |
| pycparser: parse C | 0.89× | 0.81× | never | 3.3 MiB | 18 |
| pygments: highlight | 1.03× | 1.08× | 0.0 s | 0.6 MiB | 1 |
| segno: make a QR code | 1.27× | 1.28× | 0.0 s | 0.9 MiB | 3 |
| simpy: simulate a queue | 1.07× | 1.11× | 0.1 s | 0.3 MiB | 4 |
| sqlglot: translate SQL | 0.91× | 0.78× | never | 6.0 MiB | 55 |
| sympy: expand and factor | 0.93× | 0.85× | never | 3.9 MiB | 31 |
| tinycss2: parse CSS | 1.13× | 1.16× | 0.1 s | 0.7 MiB | 5 |

"First 2 seconds" and "last quarter" compare the number of finished jobs with the default build, so below 1× the JIT was slower. The import of the library counts. "Machine code" is what the JIT held at the end. These are medians of three runs. "Functions" is how many of them make up 80% of the time on the default build, from the sampling profiler and [flatness.py](flatness.py).

Each job repeats one input. A program with more varied input runs more of its code.

## Sources

- [What's New in Python 3.15: Upgraded experimental JIT compiler](https://docs.python.org/3.15/whatsnew/3.15.html#upgraded-experimental-jit-compiler), which reports a mean gain of 7–8% on x86-64 Linux and a range from a 15% slowdown to a gain of over 100%
- [PEP 836, The Path to a Supported JIT Compiler for CPython](https://peps.python.org/pep-0836/), withdrawn
- [`PYTHON_JIT`](https://docs.python.org/3.15/using/cmdline.html#envvar-PYTHON_JIT)

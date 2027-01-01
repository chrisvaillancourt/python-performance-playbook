# Measure the JIT on your own program, and for longer than a second

`PYTHON_JIT=1` is no safe way to make a program faster. In fifteen jobs with fourteen pure Python libraries, six ran slower with the JIT, five of them by 1.10× to 1.26×. The sixth is networkx, whose time varied a lot: 1.32× in the table, and about 1.2× in three other runs. Five jobs ran faster, by 1.03× to 1.27×, and four were within noise. That is after a warm-up of five seconds. Measured from the start of the program and for ten seconds, eight jobs ended up slower and seven faster. Small benchmarks don't show this, because one hot loop is the JIT's best case.

```sh
PYTHON_JIT=1 python -c "import sys; print(sys._jit.is_enabled())"    # False: this Python has no JIT
PYTHON_JIT=0 python app.py    # compare these two on the real work,
PYTHON_JIT=1 python app.py    # and let each run for at least ten seconds
```

A short test often shows too little, of a loss as well as of a gain. In its first two seconds, sqlglot reached 0.91× of the default speed, and 0.81× at the end of ten seconds. html5lib was level at first and ended at 0.90×. None of the slow ones caught up within ten seconds. The JIT goes on compiling for that long: for sqlglot, its memory grew from 2.5 to 5.5 MiB. `pyperf` with its defaults starts a fresh process for every few timings, and showed about half of the slowdown of sqlglot in one check: 0.90×.

Three signs tell you what to expect. They were found by looking at these fifteen jobs afterwards, and each has exceptions:

- **The profile.** Count the functions that add up to 80% of the time, in the functions themselves. Of the eight jobs with five functions or fewer, four got faster, two slower, and two were within noise. Of the seven with ten or more, one got faster, four slower, and two were within noise. See [how much hot code slows the JIT down](../jit-slowdowns/README.md).
- **The memory of the JIT.** All seven jobs that ended with more than 3 MiB of executable memory were slower over ten seconds. The eight others ended with 2.0 MiB or less, and seven of them were faster. The exception is networkx. The `jit_memory` function in [that note](../jit-slowdowns/README.md) reads it from a live process.
- **`d[key]` in the hottest loop.** That operation is slower with the JIT if the dict is in a local variable. networkx is slow with only two hot functions and little machine code, partly because of such lookups.

The input matters as much as the library. markdown-it-py got faster on a page of nothing but paragraphs and slower on a varied one, which uses more of its code. So only the timing of your own program decides.

## Use it when

- The program runs for a long time in a small amount of hot Python code, and you have measured that it gets faster.

## Don't use it when

- The time is spread over dozens of functions, as in compilers and document converters. Then a gain is unlikely.
- You can't test it. The JIT is still experimental in 3.15. A proposal to turn it into a supported feature, [PEP 836](https://peps.python.org/pep-0836/), was withdrawn in October 2026.
- Most of the time is spent in C code. In [choosing a build](../choose-a-build/README.md) it made no difference there.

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

| Job | First 2 seconds | Last quarter | JIT caught up after | Executable memory | Functions |
|---|---|---|---|---|---|
| chess: count positions | 0.93× | 0.90× | never | 3.1 → 3.8 MiB | 5 |
| docutils: page to HTML | 0.92× | 0.91× | never | 1.6 → 3.3 MiB | 45 |
| html5lib: parse a page | 1.00× | 0.90× | never | 2.7 → 3.4 MiB | 10 |
| lark: parse JSON | 1.10× | 1.12× | 0.0 s | 0.4 → 0.4 MiB | 3 |
| markdown-it-py: a varied page | 0.85× | 0.88× | never | 3.1 → 4.4 MiB | 30 |
| markdown-it-py: only paragraphs | 1.17× | 1.33× | 0.3 s | 1.8 → 2.0 MiB | 18 |
| networkx: centrality | 0.83× | 0.88× | never | 0.5 → 0.5 MiB | 2 |
| pyaes: encrypt 1 KiB | 1.00× | 1.73× | 2.0 s | 0.3 → 0.4 MiB | 1 |
| pycparser: parse C | 0.96× | 0.89× | never | 2.0 → 3.3 MiB | 18 |
| pygments: highlight | 1.15× | 1.17× | 0.2 s | 0.3 → 0.6 MiB | 1 |
| segno: make a QR code | 1.25× | 1.35× | 0.0 s | 0.6 → 0.9 MiB | 3 |
| simpy: simulate a queue | 1.09× | 1.14× | 0.1 s | 0.2 → 0.3 MiB | 4 |
| sqlglot: translate SQL | 0.91× | 0.81× | never | 2.5 → 5.5 MiB | 55 |
| sympy: expand and factor | 0.92× | 0.82× | never | 1.5 → 3.8 MiB | 31 |
| tinycss2: parse CSS | 1.19× | 1.32× | 0.0 s | 0.6 → 0.7 MiB | 5 |

"First 2 seconds" and "last quarter" compare the number of finished jobs with the default build, so below 1× the JIT was slower. The import of the library counts. "Executable memory" is what the JIT held after two seconds and at the end. It counts whole pages, with some data between the code. These are medians of three runs, and the machine was busier than for the table above. An earlier run gave 0.78× for sqlglot at the end, and 1.08× in place of 1.73× for pyaes. The other jobs differed by less than 0.17×, and all were on the same side of 1×. "Functions" is how many of them make up 80% of the time on the default build, from the sampling profiler and [flatness.py](flatness.py).

Each job repeats one input. A program with more varied input runs more of its code.

## Sources

- [What's New in Python 3.15: Upgraded experimental JIT compiler](https://docs.python.org/3.15/whatsnew/3.15.html#upgraded-experimental-jit-compiler), which reports a mean gain of 7–8% on x86-64 Linux and a range from a 15% slowdown to a gain of over 100%
- [PEP 836, The Path to a Supported JIT Compiler for CPython](https://peps.python.org/pep-0836/), withdrawn
- [`PYTHON_JIT`](https://docs.python.org/3.15/using/cmdline.html#envvar-PYTHON_JIT)

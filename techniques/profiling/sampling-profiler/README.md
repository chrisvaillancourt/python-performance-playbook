# Profile with `profiling.sampling`

Python 3.15 comes with a sampling profiler that looks at the program from outside, 1,000 times a second by default. The program ran at close to its normal speed under it (@@time: a CPU for the profiler, sampling, 1 kHz@@ against @@time: a CPU for the profiler, no profiler@@ without a profiler). `profiling.tracing`, the new name of `cProfile`, made it @@ratio: a CPU for the profiler, profiling.tracing@@ slower.

Tracing also distorts the picture, because it adds a cost to every call. In the program of this benchmark, tracing gave the function with the hot loop @@shares.py: tracing@@ of the time, where sampling gave it @@shares.py: sampling, 10 kHz@@.

```sh
python -m profiling.sampling run -a app.py                   # table in the terminal
python -m profiling.sampling run -a --flamegraph -o out.html app.py
python -m profiling.sampling run -a --mode cpu app.py        # leave out waiting
python -m profiling.sampling run -a --subprocesses app.py    # a file for each worker process too
python -m profiling.sampling attach -a 12345                 # a process that is already running
python -m profiling.sampling dump -a 12345                   # where is it right now?
```

**Don't forget `-a`.** Without it you see only the main thread, and in a program with a thread pool that one just waits. Process pools need `--subprocesses`. For `asyncio`, use `--async-aware` in place of `-a`.

## Use it when

- Always first, before you change anything.
- A process in production is slow. Attaching needs no restart and no change to the code, but the process must run the same version, 3.15.
- The time goes to a mix of Python, waiting and C code. `--mode` chooses between wall-clock time, CPU time and time holding the GIL.

## Don't use it when

- You need exact call counts. That is what `profiling.tracing` does.
- The program runs for a fraction of a second. There are too few samples. Run it in a loop, or raise the rate with `-r 10khz`. Keep the default rate if the program and the profiler share one CPU, as in a small container: there, 10 kHz made the program @@ratio: one CPU for both, sampling, 10 kHz@@ slower.
- You can't get permission. Reading another process needs root or `CAP_SYS_PTRACE` on most Linux systems, and root on macOS.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 7 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| a CPU for the profiler | `no profiler` | 130 ms ±2%, baseline | 118 ms ±2%, baseline | 148 ms ±1%, baseline |
| a CPU for the profiler | `profiling.sampling, 1 kHz` | 129 ms ±2%, within noise | 119 ms ±2%, within noise | 154 ms ±8%, within noise |
| a CPU for the profiler | `profiling.sampling, 10 kHz` | 129 ms ±2%, within noise | 121 ms ±3%, within noise | 163 ms ±18%, within noise |
| a CPU for the profiler | `profiling.tracing` | 319 ms ±2%, 2.46× slower | 322 ms ±3%, 2.72× slower | 369 ms ±5%, 2.50× slower |
| one CPU for both | `no profiler` | 129 ms ±4%, baseline | 120 ms ±5%, baseline | 152 ms ±11%, baseline |
| one CPU for both | `profiling.sampling, 1 kHz` | 142 ms ±6%, within noise | 130 ms ±2%, 1.08× slower | 167 ms ±12%, within noise |
| one CPU for both | `profiling.sampling, 10 kHz` | 266 ms ±1%, 2.07× slower | 257 ms ±12%, 2.14× slower | 314 ms ±12%, 2.06× slower |
| one CPU for both | `profiling.tracing` | 322 ms ±1%, 2.50× slower | 343 ms ±12%, 2.86× slower | 384 ms ±12%, 2.52× slower |

The program times itself, so the time that a profiler needs to start and to write its report is left out. [shares.py](shares.py) compares what the two profilers say about it.

## Sources

- [`profiling.sampling`](https://docs.python.org/3.15/library/profiling.sampling.html)
- [PEP 799, A dedicated profiling package](https://peps.python.org/pep-0799/)

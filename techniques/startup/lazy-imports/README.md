# Defer imports until first use

`lazy import`, new in 3.15 (PEP 810), binds a name without loading the module. The module loads the first time the name is used, so a run that never uses it never pays for it. A command with six unused standard library imports started in 11 ms instead of 56 ms on the default build.

```python
lazy import sqlite3
lazy from http.client import HTTPSConnection

print("tool 1.0")  # neither module has been loaded yet
```

To keep the file valid on 3.14, list the modules instead. They load lazily on 3.15 and normally on 3.14:

```python
__lazy_modules__ = ["sqlite3"]

import sqlite3
```

## Use it when

- A command-line tool has subcommands or flags, such as `--version`, that need only some of its imports.
- A module is imported only for annotations or for a rare path.

Run `-X importtime` first to see which imports are worth deferring.

## Don't use it when

- Every run uses the module. The import only moves, and the total stays the same.
- Importing the module has an effect you rely on, such as registering a plugin or configuring logging.
- You need a missing dependency to fail at startup. The error moves to the first use.
- A server's first request can't afford the wait. Load what it needs before it accepts traffic.
- The import sits inside a function, a class or a `try` block. `lazy` is a syntax error there.

## Results

CPython 3.15.3 on Apple M3 Max, 16 cores, Darwin arm64. 2026-12-29, full run.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `import, unused` | 55.9 ms ±11% | baseline |
| default | `lazy import, unused` | 11.1 ms ±5% | 5.06× faster |
| default | `lazy import, all used` | 50.4 ms ±4% | within noise |
| default + JIT | `import, unused` | 55 ms ±17% | baseline |
| default + JIT | `lazy import, unused` | 11.5 ms ±7% | 4.80× faster |
| default + JIT | `lazy import, all used` | 48.6 ms ±2% | within noise |
| free-threaded | `import, unused` | 55.9 ms ±8% | baseline |
| free-threaded | `lazy import, unused` | 13.1 ms ±3% | 4.28× faster |
| free-threaded | `lazy import, all used` | 56.8 ms ±6% | within noise |

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `import, unused` | 58.8 ms ±1% | baseline |
| default | `lazy import, unused` | 8.53 ms ±2% | 6.90× faster |
| default | `lazy import, all used` | 61.9 ms ±9% | within noise |
| default + JIT | `import, unused` | 59.9 ms ±1% | baseline |
| default + JIT | `lazy import, unused` | 8.63 ms ±1% | 6.94× faster |
| default + JIT | `lazy import, all used` | 58.9 ms ±3% | within noise |
| free-threaded | `import, unused` | 67.6 ms ±2% | baseline |
| free-threaded | `lazy import, unused` | 9.77 ms ±2% | 6.92× faster |
| free-threaded | `lazy import, all used` | 68 ms ±2% | within noise |

Each run starts a fresh interpreter, imports six standard library modules (listed in [bench.py](bench.py)), prints one line and exits. The times include starting the interpreter.

## Sources

- [What's New in Python 3.15: explicit lazy imports](https://docs.python.org/3.15/whatsnew/3.15.html#pep-810-explicit-lazy-imports)
- [PEP 810](https://peps.python.org/pep-0810/)

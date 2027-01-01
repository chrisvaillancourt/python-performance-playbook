# Defer imports until first use

`lazy import`, new in 3.15 (PEP 810), binds a name without loading the module. The module loads the first time the name is used, so a run that never uses it never pays for it. A command with six unused standard library imports started in @@time: lazy import, unused@@ instead of @@time: import, unused@@ on the default build.

```python
lazy import sqlite3
lazy from http.client import HTTPSConnection

print("tool 1.0")  # neither module has been loaded yet
```

An import inside the function that needs it saves the same (@@time: import inside a function, unused@@) and works on every version. `lazy import` keeps the imports at the top, and one line covers all functions. To keep a file valid on 3.14, list the modules instead. They load lazily on 3.15 and normally on 3.14:

```python
__lazy_modules__ = ["sqlite3"]

import sqlite3
```

## Use it when

- A command-line tool has subcommands or flags, such as `--version`, that need only some of its imports.
- A module is imported only for a rare path, or for the annotations of functions. `@dataclass`, `NamedTuple` and `TypedDict` load it when the class is created.

Run `-X importtime` first to see which imports are worth deferring.

## Don't use it when

- Every run uses the module. The import only moves, and the total stays the same.
- Importing the module has an effect you rely on, such as registering a plugin or configuring logging.
- You need a missing dependency to fail at startup. The error moves to the first use.
- A server's first request can't afford the wait. Load what it needs before it accepts traffic.
- The import sits inside a function, a class or a `try` block. `lazy` is a syntax error there.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 0 of 12 timings vary by more than 10%.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `import, unused` | 75 ms ±8% | baseline |
| default | `lazy import, unused` | 11.3 ms ±4% | 6.65× faster |
| default | `import inside a function, unused` | 11.1 ms ±4% | 6.74× faster |
| default | `lazy import, all used` | 74 ms ±5% | within noise |
| default + JIT | `import, unused` | 74.4 ms ±6% | baseline |
| default + JIT | `lazy import, unused` | 11.4 ms ±5% | 6.52× faster |
| default + JIT | `import inside a function, unused` | 10.9 ms ±5% | 6.84× faster |
| default + JIT | `lazy import, all used` | 68.6 ms ±5% | within noise |
| free-threaded | `import, unused` | 79.4 ms ±3% | baseline |
| free-threaded | `lazy import, unused` | 11.1 ms ±3% | 7.15× faster |
| free-threaded | `import inside a function, unused` | 11.1 ms ±2% | 7.14× faster |
| free-threaded | `lazy import, all used` | 78.7 ms ±2% | within noise |

Each run starts a fresh interpreter, imports six standard library modules (listed in [bench.py](bench.py)), prints one line and exits. The times include starting the interpreter. An earlier run on an Apple M3 Max took 55.9 ms with unused imports and 11.1 ms with lazy ones.

## Sources

- [What's New in Python 3.15: explicit lazy imports](https://docs.python.org/3.15/whatsnew/3.15.html#pep-810-explicit-lazy-imports)
- [PEP 810](https://peps.python.org/pep-0810/)

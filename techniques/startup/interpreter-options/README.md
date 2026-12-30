# Don't expect faster code from `-OO` or `-I`

Interpreter options do little for speed. `-OO` made no difference to the start of an empty program, and neither did `-I`. `-S`, which skips the `site` module, saved a little (8.26 ms without it, 5.99 ms with it), but the program then can't import installed packages.

```sh
python -O app.py     # removes assert statements and `if __debug__:` blocks, nothing else
python -OO app.py    # removes docstrings too
```

The name "optimize" is misleading. `-O` doesn't turn on any optimization of ordinary code.

## Use it when

- `-S` or `-I -S`: a tiny script that uses only the standard library and is started thousands of times.
- `-O`: asserts in hot code show up in a profile, and none of them guards against bad input.

## Don't use it when

- You want a program to start faster. Defer [imports](../lazy-imports/README.md) instead. A single large import costs more than all of this.
- Code or libraries use `assert` for checks that must happen, or read `__doc__`, as some command-line and API frameworks do.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `python` | 8.26 ms ±2% | baseline |
| default | `python -I` | 8.16 ms ±2% | within noise |
| default | `python -S` | 5.99 ms ±1% | 1.38× faster |
| default | `python -OO` | 8.31 ms ±2% | within noise |
| default + JIT | `python` | 8.36 ms ±2% | baseline |
| default + JIT | `python -I` | 8.14 ms ±1% | within noise |
| default + JIT | `python -S` | 5.99 ms ±1% | 1.40× faster |
| default + JIT | `python -OO` | 8.26 ms ±2% | within noise |
| free-threaded | `python` | 9.63 ms ±2% | baseline |
| free-threaded | `python -I` | 9.68 ms ±1% | within noise |
| free-threaded | `python -S` | 6.65 ms ±1% | 1.45× faster |
| free-threaded | `python -OO` | 9.68 ms ±1% | within noise |

## Sources

- [Command line options](https://docs.python.org/3.15/using/cmdline.html#cmdoption-O)

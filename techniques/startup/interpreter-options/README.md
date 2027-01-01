# Ship compiled `.pyc` files, and don't expect faster code from `-OO` or `-I`

Without compiled files, Python compiles every module at each start, and `import asyncio` took @@ratio: import asyncio, no .pyc files@@ as long. That happens when Python can't write them: on a read-only disk, without write access, or with `PYTHONDONTWRITEBYTECODE=1`. A new container compiles again too, if its image lacks them. The official Docker images of Python have none for the standard library, and uv makes none for packages unless `UV_COMPILE_BYTECODE=1` is set.

```dockerfile
RUN python -m compileall -q /usr/local/lib/python3.15          # the last step of the build
RUN python -m compileall -q -o 1 /usr/local/lib/python3.15     # only if you start with -O
```

Options do little. `-OO` and `-I` made no difference to the start of an empty program. `-S` saved a little (@@time: empty program, python@@ without it, @@time: empty program, python -S@@ with it), but the program then can't import installed packages.

`-O` only removes `assert` statements and `if __debug__:` blocks, and `-OO` docstrings too. Both need compiled files of their own: with only the normal ones, `import asyncio` under `-OO` took @@ratio: import asyncio, python -OO, only normal .pyc files exist@@ as long.

## Use it when

- Compile ahead: you build a container image, or install for another user.
- `-S` or `-I -S`: a tiny script that uses only the standard library and is started thousands of times.
- `-O`: asserts in hot code show up in a profile, and none of them guards against bad input.

## Don't use it when

- The compiled files exist and the start is still slow. Defer [imports](../lazy-imports/README.md).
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

In the second case Python can read compiled files but not write them. `-I` ignores `PYTHON_JIT`, so its time in the column with the JIT is one without it.

## Sources

- [Command line options](https://docs.python.org/3.15/using/cmdline.html#cmdoption-O) and [`compileall`](https://docs.python.org/3.15/library/compileall.html)
- [The official Dockerfile](https://github.com/docker-library/python/blob/master/3.15/slim-trixie/Dockerfile), which deletes `*.pyc`, and [uv: compiling bytecode](https://docs.astral.sh/uv/guides/integration/docker/#compiling-bytecode)

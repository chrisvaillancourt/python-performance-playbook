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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 3 of 24 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| empty program | `python` | 9.51 ms ±1%, baseline | 9.53 ms ±1%, baseline | 11.4 ms ±11%, baseline |
| empty program | `python -I` | 9.63 ms ±1%, within noise | 9.7 ms ±3%, within noise | 11.4 ms ±7%, within noise |
| empty program | `python -S` | 6.53 ms ±1%, 1.46× faster | 6.63 ms ±1%, 1.44× faster | 7.5 ms ±4%, 1.52× faster |
| empty program | `python -OO` | 9.64 ms ±2%, within noise | 9.88 ms ±3%, within noise | 10.6 ms ±1%, within noise |
| `import asyncio` | `python, .pyc files exist` | 47.7 ms ±1%, baseline | 48 ms ±3%, baseline | 56.5 ms ±1%, baseline |
| `import asyncio` | `python -OO, its own .pyc files exist` | 45 ms ±1%, 1.06× faster | 45.4 ms ±3%, within noise | 59.7 ms ±18%, within noise |
| `import asyncio` | `python -OO, only normal .pyc files exist` | 243 ms ±5%, 5.09× slower | 245 ms ±5%, 5.09× slower | 273 ms ±11%, 4.83× slower |
| `import asyncio` | `python, no .pyc files` | 249 ms ±8%, 5.21× slower | 248 ms ±7%, 5.17× slower | 268 ms ±2%, 4.74× slower |

In the second case Python can read compiled files but not write them. `-I` ignores `PYTHON_JIT`, so its time in the column with the JIT is one without it.

## Sources

- [Command line options](https://docs.python.org/3.15/using/cmdline.html#cmdoption-O) and [`compileall`](https://docs.python.org/3.15/library/compileall.html)
- [The official Dockerfile](https://github.com/docker-library/python/blob/master/3.15/slim-trixie/Dockerfile), which deletes `*.pyc`, and [uv: compiling bytecode](https://docs.astral.sh/uv/guides/integration/docker/#compiling-bytecode)

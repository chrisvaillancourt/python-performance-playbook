# Find slow imports with `-X importtime`

`-X importtime` prints how long each module took to load, by itself and with everything it imports. The measurement slowed the start of `import asyncio` only slightly (41.7 ms without it and 44 ms with it), so the numbers can be trusted.

```sh
python -X importtime -c "import yourtool" 2> imports.txt
sort -t '|' -k 2 -n imports.txt | tail        # the most expensive, with what they import
```

The second column is cumulative. Look for a large number there whose module your command doesn't need, and make it a [`lazy import`](../lazy-imports/README.md).

`-X importtime=2` (3.14) also lists modules that were loaded already, which shows who else needs them.

## Use it when

- A command-line tool, a test run or a serverless function starts slowly.
- Before you make any import lazy, and after, to see that it is gone.

## Don't use it when

- Startup is slow for another reason, such as reading configuration or opening connections. Use [the sampling profiler](../../profiling/sampling-profiler/README.md), which sees both.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `python -c "import asyncio"` | 41.7 ms ±2% | baseline |
| default | `python -X importtime ...` | 44 ms ±1% | 1.05× slower |
| default + JIT | `python -c "import asyncio"` | 41.3 ms ±1% | baseline |
| default + JIT | `python -X importtime ...` | 44.9 ms ±1% | 1.09× slower |
| free-threaded | `python -c "import asyncio"` | 50.2 ms ±2% | baseline |
| free-threaded | `python -X importtime ...` | 53.3 ms ±2% | 1.06× slower |

The times include starting the interpreter.

## Sources

- [`-X importtime`](https://docs.python.org/3.15/using/cmdline.html#cmdoption-X)

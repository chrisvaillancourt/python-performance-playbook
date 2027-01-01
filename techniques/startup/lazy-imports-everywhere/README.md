# Try `-X lazy_imports=all` to find imports worth deferring

Python 3.15 can make every top-level import lazy without a change to the code. That started `python -m asyncio --help` 1.17× faster and `python -m unittest --help` 1.29× faster. Use it as an experiment: if a command gets much faster, write `lazy import` for the modules that matter.

```sh
python -X lazy_imports=all -m yourtool --help
PYTHON_LAZY_IMPORTS=all yourtool --help
```

`sys.set_lazy_imports("all")` does the same from your own entry point. Don't use `sys.set_lazy_imports_filter` to limit it to your package. The filter is also asked about imports that say `lazy` themselves, and when it returns `False`, they become eager: libraries then load what they meant to defer.

## Use it when

- You want to know quickly what a command would gain from lazy imports.
- You control the whole program and its tests pass in this mode.

## Don't use it when

- Modules register themselves when they are imported, such as plugins, database models or codecs. In a test for this note, a registry that a plain import fills stayed empty in this mode.
- A missing dependency should be found at startup. The error comes at first use instead. Imports inside `try` stay eager, so the usual `try: import x / except ImportError` still works. An import inside `with suppress(ImportError)` becomes lazy, and fails later.
- You publish a library. The setting belongs to the application. In a library, write [`lazy import`](../lazy-imports/README.md).

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| `python -m asyncio --help` | `as written` | 66.7 ms ±2%, baseline | 66.8 ms ±2%, baseline | 77.2 ms ±2%, baseline |
| `python -m asyncio --help` | `-X lazy_imports=all` | 57.1 ms ±2%, 1.17× faster | 57.5 ms ±2%, 1.16× faster | 66.3 ms ±4%, 1.16× faster |
| `python -m unittest --help` | `as written` | 43 ms ±2%, baseline | 42.3 ms ±2%, baseline | 50.9 ms ±2%, baseline |
| `python -m unittest --help` | `-X lazy_imports=all` | 33.2 ms ±2%, 1.29× faster | 33.2 ms ±1%, 1.27× faster | 38.2 ms ±1%, 1.33× faster |
| `python -m json --help` | `as written` | 33.4 ms ±2%, baseline | 32 ms ±2%, baseline | 37.7 ms ±1%, baseline |
| `python -m json --help` | `-X lazy_imports=all` | 31.6 ms ±2%, 1.06× faster | 31.5 ms ±3%, within noise | 37.2 ms ±2%, within noise |

The times include starting the interpreter.

## Sources

- [`-X lazy_imports`](https://docs.python.org/3.15/using/cmdline.html#cmdoption-X)
- [`sys.set_lazy_imports`](https://docs.python.org/3.15/library/sys.html#sys.set_lazy_imports), [`sys.set_lazy_imports_filter`](https://docs.python.org/3.15/library/sys.html#sys.set_lazy_imports_filter)
- [PEP 810](https://peps.python.org/pep-0810/)

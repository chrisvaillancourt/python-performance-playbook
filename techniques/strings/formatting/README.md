# Format with f-strings, and join two strings with `+`

F-strings are the best default, but not by as much as often claimed. For joining five strings an f-string was @@ratio: f-string against +, five strings@@ than `+`, and for three @@ratio: f-string against +, three strings@@. For two strings it was @@ratio: f-string against +, two strings@@.

For text with an integer and a rounded float it was @@ratio: f-string against %, text and numbers@@ than `%` formatting. `str.format`, which has to parse the format on every call, was @@ratio: str.format against %, text and numbers@@.

With `{n:d}` in place of `{n}` the f-string was @@ratio: f-string with :d against %, text and numbers@@ than `%`. An integer without a code takes a short cut that `:d` misses. Both give the same text for an `int`, but `:d` is also a check: it raises an error for `3.0`, and it writes `True` as `1`.

```python
path = f"/{user}/{name}.txt"
key = prefix + name  # only two strings
line = f"{name}: {count} {ratio:.2f}"  # {count:d} if a float must not slip through
```

## Use it when

- You write new code that puts values into text.
- You find a chain of `+` that joins several strings.

## Don't use it when

- You would rewrite working `%` formatting only for speed. There is little to gain.
- You would remove `:d` from working code. It saves a few dozen nanoseconds and can change the output.
- You pass the text to a logger that may be disabled. Let the logger do the formatting: `logger.debug("user %s", user)`. See [disabled logging](../../io/disabled-logging/README.md).
- The text goes into SQL, HTML or a shell. Use query parameters, or a [template string](https://docs.python.org/3.15/library/string.templatelib.html) (3.14 and later), whose parts a library can escape.
- The format comes from a file or a translation. That is what `str.format` is for.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| text and numbers | `"%s: %d %.2f" % (...)` | 171 µs ±1%, baseline | 164 µs ±2%, baseline | 175 µs ±2%, baseline |
| text and numbers | `"{}: {} {:.2f}".format(...)` | 194 µs ±7%, 1.13× slower | 185 µs ±2%, 1.13× slower | 207 µs ±1%, 1.18× slower |
| text and numbers | `f"{name}: {n} {x:.2f}"` | 173 µs ±2%, within noise | 162 µs ±3%, within noise | 187 µs ±1%, 1.07× slower |
| text and numbers | `f"{name}: {n:d} {x:.2f}"` | 204 µs ±2%, 1.19× slower | 194 µs ±2%, 1.18× slower | 221 µs ±1%, 1.26× slower |
| five strings | `"/" + name + "/" + name + ".txt"` | 80.9 µs ±2%, baseline | 71.8 µs ±3%, baseline | 81 µs ±2%, baseline |
| five strings | `"/%s/%s.txt" % (...)` | 52.1 µs ±2%, 1.55× faster | 46.2 µs ±2%, 1.55× faster | 52.7 µs ±2%, 1.54× faster |
| five strings | `"".join((...))` | 55.1 µs ±3%, 1.47× faster | 48.9 µs ±1%, 1.47× faster | 57.9 µs ±0%, 1.40× faster |
| five strings | `f"/{name}/{name}.txt"` | 40.8 µs ±1%, 1.98× faster | 36.6 µs ±2%, 1.96× faster | 42.6 µs ±0%, 1.90× faster |

Each run formats 1,000 strings.

## Sources

- [f-strings](https://docs.python.org/3.15/reference/lexical_analysis.html#f-strings)
- [`string.templatelib`](https://docs.python.org/3.15/library/string.templatelib.html)

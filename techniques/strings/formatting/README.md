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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 13 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| text and numbers | `"%s: %d %.2f" % (...)` | 235 µs ±1%, baseline | 228 µs ±2%, baseline | 245 µs ±0%, baseline |
| text and numbers | `"{}: {} {:.2f}".format(...)` | 254 µs ±1%, 1.08× slower | 255 µs ±10%, within noise | 272 µs ±1%, 1.11× slower |
| text and numbers | `f"{name}: {n} {x:.2f}"` | 238 µs ±1%, within noise | 231 µs ±7%, within noise | 252 µs ±1%, 1.03× slower |
| text and numbers | `f"{name}: {n:d} {x:.2f}"` | 284 µs ±15%, 1.21× slower | 281 µs ±16%, 1.23× slower | 288 µs ±0%, 1.18× slower |
| two strings | `a + b` | 29.2 µs ±11%, baseline | 32.7 µs ±27%, baseline | 31.3 µs ±1%, baseline |
| two strings | `f"{a}{b}"` | 33.7 µs ±2%, 1.15× slower | 29.7 µs ±3%, within noise | 36.5 µs ±1%, 1.17× slower |
| three strings | `a + "/" + b` | 51.6 µs ±2%, baseline | 45.9 µs ±18%, baseline | 51.9 µs ±1%, baseline |
| three strings | `f"{a}/{b}"` | 37.2 µs ±6%, 1.39× faster | 34.4 µs ±18%, within noise | 42.7 µs ±17%, 1.21× faster |
| five strings | `"/" + a + "/" + b + ".txt"` | 86.7 µs ±2%, baseline | 79.3 µs ±13%, baseline | 91.8 µs ±13%, baseline |
| five strings | `"/%s/%s.txt" % (...)` | 56 µs ±1%, 1.55× faster | 54.2 µs ±22%, 1.46× faster | 60.1 µs ±6%, 1.53× faster |
| five strings | `"".join((...))` | 67.5 µs ±27%, within noise | 63.1 µs ±29%, within noise | 65.2 µs ±1%, 1.41× faster |
| five strings | `f"/{a}/{b}.txt"` | 45.8 µs ±1%, 1.89× faster | 40.5 µs ±4%, 1.96× faster | 48.1 µs ±1%, 1.91× faster |

Each run formats 1,000 strings.

## Sources

- [f-strings](https://docs.python.org/3.15/reference/lexical_analysis.html#f-strings)
- [`string.templatelib`](https://docs.python.org/3.15/library/string.templatelib.html)

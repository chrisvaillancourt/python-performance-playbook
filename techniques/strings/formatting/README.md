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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 15 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| text and numbers | `"%s: %d %.2f" % (...)` | 235 µs ±2%, baseline | 230 µs ±4%, baseline | 254 µs ±9%, baseline |
| text and numbers | `"{}: {} {:.2f}".format(...)` | 257 µs ±3%, 1.09× slower | 264 µs ±16%, within noise | 292 µs ±14%, within noise |
| text and numbers | `f"{name}: {n} {x:.2f}"` | 259 µs ±19%, within noise | 242 µs ±17%, within noise | 259 µs ±15%, within noise |
| text and numbers | `f"{name}: {n:d} {x:.2f}"` | 306 µs ±21%, 1.30× slower | 277 µs ±17%, within noise | 287 µs ±1%, 1.13× slower |
| two strings | `a + b` | 29.9 µs ±18%, baseline | 25.5 µs ±16%, baseline | 31.9 µs ±6%, baseline |
| two strings | `f"{a}{b}"` | 33.5 µs ±2%, within noise | 29.4 µs ±1%, within noise | 35.9 µs ±2%, 1.12× slower |
| three strings | `a + "/" + b` | 51.4 µs ±1%, baseline | 42.5 µs ±8%, baseline | 51 µs ±2%, baseline |
| three strings | `f"{a}/{b}"` | 37.5 µs ±7%, 1.37× faster | 35.1 µs ±18%, within noise | 39.8 µs ±2%, 1.28× faster |
| five strings | `"/" + a + "/" + b + ".txt"` | 95.7 µs ±20%, baseline | 80 µs ±15%, baseline | 87.7 µs ±2%, baseline |
| five strings | `"/%s/%s.txt" % (...)` | 57.4 µs ±8%, 1.67× faster | 54.3 µs ±20%, 1.47× faster | 59.3 µs ±2%, 1.48× faster |
| five strings | `"".join((...))` | 61.8 µs ±10%, 1.55× faster | 53.5 µs ±5%, 1.50× faster | 64.9 µs ±1%, 1.35× faster |
| five strings | `f"/{a}/{b}.txt"` | 48.6 µs ±9%, 1.97× faster | 40.9 µs ±4%, 1.96× faster | 53.3 µs ±23%, 1.65× faster |

Each run formats 1,000 strings.

## Sources

- [f-strings](https://docs.python.org/3.15/reference/lexical_analysis.html#f-strings)
- [`string.templatelib`](https://docs.python.org/3.15/library/string.templatelib.html)

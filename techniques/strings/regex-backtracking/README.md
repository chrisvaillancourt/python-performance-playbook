# Use possessive quantifiers where a pattern can blow up

A pattern such as `(\w+\s?)+:` can split the same letters into groups in a huge number of ways. When the text doesn't match, the engine tries all of them. On only 18 letters the failed match took @@time: nested pattern, fails after 18 characters@@, and each extra letter doubles it. With possessive quantifiers it took @@time: possessive pattern, fails after 18 characters@@.

That fixes a single attempt. But `search`, `findall` and `sub` start a new attempt at every character, so long texts stay slow: without a match, `search` took @@time: safe.search, 1,000 characters@@ for 1,000 characters and @@time: safe.search, 10,000 characters@@ for 10,000. Test text from users with `fullmatch` or `match`, or search it with the package `google-re2`, which never backtracks and took @@time: re2 search, 10,000 characters@@.

```python
slow = re.compile(r"(?:\w+\s?)+:")
safe = re.compile(r"(?:\w++\s?)++:")  # possessive: never gives characters back
simple = re.compile(r"\w[\w\s]*:")  # simpler, but also accepts several spaces in a row

if len(text) <= 1000 and safe.fullmatch(text):  # one attempt, and a limit on the length
    ...

found = re2.compile(r"(?:\w+\s?)+:").search(text)  # `import re2`, from google-re2
```

Possessive quantifiers came with Python 3.11.

## Use it when

- A quantifier sits inside another one, or two neighbors can match the same characters, as in `\s*\s*` or `(a|a)*`.
- The text comes from users. One short request can block a worker for minutes.

## Don't use it when

- The rest of the pattern needs a character that the quantifier takes. `\w++s` never matches `"cats"`, because `\w++` keeps the `s`.
- You can write the pattern without nesting. Check that it accepts the same texts.
- `google-re2`: the pattern has lookarounds or backreferences, or you use the free-threaded build, for which it has no wheel. Its `\w`, `\d` and `\s` match only ASCII. For all letters write `[\p{L}\p{N}_]`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 14 of 38 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| matches | `(?:\w+\s?)+:` | 248 ns ±4%, baseline | 266 ns ±25%, baseline | 276 ns ±20%, baseline |
| matches | `(?:\w++\s?)++:` | 233 ns ±1%, 1.07× faster | 234 ns ±10%, within noise | 226 ns ±12%, within noise |
| matches | `\w[\w\s]*:` | 174 ns ±1%, 1.43× faster | 167 ns ±2%, 1.59× faster | 159 ns ±2%, 1.73× faster |
| matches | `re2: (?:\w+\s?)+:` | 2.38 µs ±2%, 9.60× slower | 2.44 µs ±8%, 9.16× slower | not available |
| fails after 18 characters | `(?:\w+\s?)+:` | 9.74 ms ±8%, baseline | 9.53 ms ±2%, baseline | 9.94 ms ±5%, baseline |
| fails after 18 characters | `(?:\w++\s?)++:` | 186 ns ±5%, 52410.30× faster | 178 ns ±3%, 53456.05× faster | 167 ns ±2%, 59502.94× faster |
| fails after 18 characters | `\w[\w\s]*:` | 190 ns ±24%, 51233.11× faster | 174 ns ±23%, 54623.89× faster | 145 ns ±2%, 68764.36× faster |
| fails after 18 characters | `re2: (?:\w+\s?)+:` | 1.07 µs ±3%, 9107.55× faster | 1.04 µs ±5%, 9130.95× faster | not available |
| nothing to find in 1,000 characters | `safe.search(text)` | 2.37 ms ±13%, baseline | 2.23 ms ±3%, baseline | 3.18 ms ±18%, baseline |
| nothing to find in 1,000 characters | `safe.fullmatch(text)` | 5.46 µs ±5%, 433.43× faster | 7.16 µs ±24%, 311.79× faster | 7.44 µs ±6%, 426.91× faster |
| nothing to find in 1,000 characters | `re2: slow.search(text)` | 2.42 µs ±2%, 979.71× faster | 2.55 µs ±19%, 874.62× faster | not available |
| nothing to find in 10,000 characters | `safe.search(text)` | 256 ms ±22%, baseline | 252 ms ±22%, baseline | 337 ms ±16%, baseline |
| nothing to find in 10,000 characters | `safe.fullmatch(text)` | 54.2 µs ±1%, 4719.14× faster | 55.2 µs ±4%, 4573.40× faster | 80.4 µs ±18%, 4191.36× faster |
| nothing to find in 10,000 characters | `re2: slow.search(text)` | 14.6 µs ±3%, 17507.03× faster | 14.5 µs ±1%, 17354.92× faster | not available |

## Sources

- [Regular expression syntax: `*+`, `++`, `?+` and `(?>...)`](https://docs.python.org/3.15/library/re.html#regular-expression-syntax)
- [RE2](https://github.com/google/re2), which promises linear time, and [google-re2](https://pypi.org/project/google-re2/) for Python

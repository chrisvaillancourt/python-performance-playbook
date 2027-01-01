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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 11 of 38 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| matches | `(?:\w+\s?)+:` | 245 ns ±1%, baseline | 270 ns ±24%, baseline | 243 ns ±2%, baseline |
| matches | `(?:\w++\s?)++:` | 235 ns ±2%, 1.04× faster | 248 ns ±21%, within noise | 234 ns ±21%, within noise |
| matches | `\w[\w\s]*:` | 173 ns ±2%, 1.42× faster | 170 ns ±11%, 1.59× faster | 159 ns ±2%, 1.53× faster |
| matches | `re2: (?:\w+\s?)+:` | 2.41 µs ±10%, 9.81× slower | 2.73 µs ±23%, 10.12× slower | not available |
| fails after 18 characters | `(?:\w+\s?)+:` | 9.43 ms ±1%, baseline | 9.55 ms ±5%, baseline | 9.76 ms ±1%, baseline |
| fails after 18 characters | `(?:\w++\s?)++:` | 194 ns ±18%, 48529.59× faster | 175 ns ±1%, 54509.01× faster | 168 ns ±9%, 57980.37× faster |
| fails after 18 characters | `\w[\w\s]*:` | 167 ns ±14%, 56621.25× faster | 155 ns ±1%, 61508.13× faster | 142 ns ±0%, 68750.61× faster |
| fails after 18 characters | `re2: (?:\w+\s?)+:` | 1.06 µs ±3%, 8886.82× faster | 1.05 µs ±8%, 9133.28× faster | not available |
| nothing to find in 1,000 characters | `safe.search(text)` | 2.29 ms ±13%, baseline | 2.24 ms ±7%, baseline | 3.23 ms ±17%, baseline |
| nothing to find in 1,000 characters | `safe.fullmatch(text)` | 5.38 µs ±1%, 425.28× faster | 5.36 µs ±1%, 417.55× faster | 7.28 µs ±2%, 443.26× faster |
| nothing to find in 1,000 characters | `re2: slow.search(text)` | 2.39 µs ±1%, 956.25× faster | 2.36 µs ±1%, 946.75× faster | not available |
| nothing to find in 10,000 characters | `safe.search(text)` | 240 ms ±19%, baseline | 225 ms ±9%, baseline | 298 ms ±1%, baseline |
| nothing to find in 10,000 characters | `safe.fullmatch(text)` | 59.6 µs ±19%, 4033.45× faster | 54.2 µs ±1%, 4152.14× faster | 71.9 µs ±5%, 4146.54× faster |
| nothing to find in 10,000 characters | `re2: slow.search(text)` | 14.9 µs ±5%, 16095.18× faster | 14.6 µs ±4%, 15440.84× faster | not available |

## Sources

- [Regular expression syntax: `*+`, `++`, `?+` and `(?>...)`](https://docs.python.org/3.15/library/re.html#regular-expression-syntax)
- [RE2](https://github.com/google/re2), which promises linear time, and [google-re2](https://pypi.org/project/google-re2/) for Python

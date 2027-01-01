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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| matches | `(?:\w+\s?)+:` | 229 ns ±2%, baseline | 215 ns ±1%, baseline | 233 ns ±2%, baseline |
| matches | `(?:\w++\s?)++:` | 217 ns ±2%, 1.06× faster | 205 ns ±1%, 1.05× faster | 206 ns ±2%, 1.13× faster |
| matches | `\w[\w\s]*:` | 159 ns ±1%, 1.43× faster | 150 ns ±1%, 1.43× faster | 155 ns ±2%, 1.51× faster |
| fails after 18 characters | `(?:\w+\s?)+:` | 8.98 ms ±1%, baseline | 8.88 ms ±1%, baseline | 9.34 ms ±2%, baseline |
| fails after 18 characters | `(?:\w++\s?)++:` | 165 ns ±1%, 54568.75× faster | 158 ns ±1%, 56335.69× faster | 160 ns ±2%, 58398.78× faster |
| fails after 18 characters | `\w[\w\s]*:` | 145 ns ±0%, 61946.76× faster | 141 ns ±2%, 62981.22× faster | 136 ns ±2%, 68850.55× faster |

## Sources

- [Regular expression syntax: `*+`, `++`, `?+` and `(?>...)`](https://docs.python.org/3.15/library/re.html#regular-expression-syntax)
- [RE2](https://github.com/google/re2), which promises linear time, and [google-re2](https://pypi.org/project/google-re2/) for Python

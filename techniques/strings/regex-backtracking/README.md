# Use possessive quantifiers where a pattern can blow up

A pattern such as `(\w+\s?)+:` can split the same letters into groups in a huge number of ways. When the text doesn't match, the engine tries all of them. On a string of only 18 letters the failed match took 8.98 ms, and each extra letter doubles it. With possessive quantifiers it took 165 ns.

```python
slow = re.compile(r"(?:\w+\s?)+:")
safe = re.compile(r"(?:\w++\s?)++:")  # possessive: never gives characters back
best = re.compile(r"\w[\w\s]*:")  # no nested quantifier at all
```

`x++`, `x*+` and `x?+` keep what they matched. `(?>...)` does the same for a whole group. Both came with Python 3.11.

## Use it when

- A quantifier sits inside another one, or two neighbors can match the same characters, as in `\s*\s*` or `(a|a)*`.
- The text comes from users. A pattern like this lets one request block a worker for minutes.

## Don't use it when

- The rest of the pattern needs a character that the quantifier takes. `\w++s` never matches `"cats"`, because `\w++` keeps the `s`.
- You can write the pattern without nesting. That is the best fix.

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

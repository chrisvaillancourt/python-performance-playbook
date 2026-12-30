# Use `translate` for characters that are rare or deleted, and chained `.replace()` otherwise

Which one wins depends on the text. When there was nothing to escape, `str.translate` was the fastest, and four chained `.replace()` calls were 2.24× slower. When 385 characters in 1,540 had to be escaped, the chained calls were 3.73× faster than `translate`. A regular expression with a function lost both times.

For deleting characters `translate` is the clear choice. Removing five vowels with five `.replace()` calls was 2.55× slower, and a comprehension over the characters 11.2× slower.

```python
NO_VOWELS = str.maketrans("", "", "aeiou")  # once, at module level
text = text.translate(NO_VOWELS)

text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
```

`translate` has a fast path for ASCII text that maps each character to at most one other. It leaves that path as soon as it meets a character with a longer replacement.

## Use it when

- `translate`: you delete characters, swap single characters, or expect few matches.
- Chained `.replace()`: a handful of characters, and most texts contain them. The standard library's `html.escape` works this way.

## Don't use it when

- One replacement produces text that a later `.replace()` would change. Replace `&` first when you escape HTML. With `translate` the order doesn't matter.
- There are dozens of characters to map. Each `.replace()` is another pass over the text.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| escape, many matches | `text.translate(table)` | 22.5 µs ±2%, baseline | 21.7 µs ±1%, baseline | 19.6 µs ±2%, baseline |
| escape, many matches | `four chained .replace() calls` | 6.05 µs ±2%, 3.73× faster | 5.85 µs ±2%, 3.71× faster | 6.22 µs ±2%, 3.14× faster |
| escape, many matches | `pattern.sub(function, text)` | 49.6 µs ±2%, 2.20× slower | 43.2 µs ±2%, 1.99× slower | 47.5 µs ±15%, 2.43× slower |
| escape, no matches | `text.translate(table)` | 957 ns ±0%, baseline | 962 ns ±0%, baseline | 1.07 µs ±1%, baseline |
| escape, no matches | `four chained .replace() calls` | 2.15 µs ±5%, 2.24× slower | 2.1 µs ±0%, 2.18× slower | 2.09 µs ±1%, 1.96× slower |
| escape, no matches | `pattern.sub(function, text)` | 3.61 µs ±2%, 3.77× slower | 3.68 µs ±0%, 3.83× slower | 3.68 µs ±1%, 3.46× slower |
| delete five vowels | `text.translate(table)` | 2.34 µs ±2%, baseline | 2.41 µs ±1%, baseline | 2.17 µs ±1%, baseline |
| delete five vowels | `five .replace() calls` | 5.98 µs ±1%, 2.55× slower | 6.15 µs ±1%, 2.55× slower | 5.93 µs ±2%, 2.73× slower |
| delete five vowels | `"".join([c for c in text if ...])` | 26.3 µs ±0%, 11.21× slower | 22.4 µs ±2%, 9.29× slower | 28.7 µs ±1%, 13.20× slower |

## Sources

- [`str.translate`](https://docs.python.org/3.15/builtins/stdtypes.html#str.translate), [`str.replace`](https://docs.python.org/3.15/builtins/stdtypes.html#str.replace)

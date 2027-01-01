# Use `translate` to delete or swap characters in ASCII text, and `.replace()` otherwise

`str.translate` is fast only for ASCII text in which each character becomes at most one other. There, deleting five vowels was @@ratio: translate against five .replace() calls, delete five vowels@@ than with five `.replace()` calls. In a French text it was @@ratio: translate against five .replace() calls, delete five vowels, French@@.

Escaping doesn't fit, because `&` becomes `&amp;`. From the first such character on, `translate` takes its slow path. One `&` near the start of 1,500 characters made it @@ratio: translate against html.escape, one match near the start@@ than `html.escape`, which is a chain of five `.replace()` calls.

```python
page = f'<a title="{html.escape(title)}">'  # also escapes quotes, which an attribute needs

NO_VOWELS = str.maketrans("", "", "aeiou")  # once, at module level
text = text.translate(NO_VOWELS)

field = field.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")
```

## Use it when

- `translate`: you delete or swap several characters, and the texts are ASCII.
- `html.escape`: you put text into HTML. In a chain of your own it is easy to forget the quotes.
- `markupsafe.escape`: you escape a lot of HTML. This package, which Jinja uses, was @@ratio: markupsafe against html.escape, many matches@@ than `html.escape` with many matches and @@ratio: markupsafe against html.escape, no match@@ with none.
- Chained `.replace()`: other escapes, and text in any language.

## Don't use it when

- One replacement produces text that a later `.replace()` would change. Replace the escape character first, such as the backslash above. With `translate` the order doesn't matter.
- There are dozens of characters to map. Each `.replace()` is another pass over the text.
- The text goes into a `<script>`, a style or the address of a link. Escaping HTML doesn't make it safe there.
- `markupsafe`: you need a plain `str`. It returns `Markup`, which escapes everything you add to it.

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
- [`html.escape`](https://docs.python.org/3.15/library/html.html#html.escape), [MarkupSafe](https://pypi.org/project/MarkupSafe/)
- [The fast path of `translate`](https://github.com/python/cpython/blob/3.15/Objects/unicodeobject.c), in `_PyUnicode_TranslateCharmap`

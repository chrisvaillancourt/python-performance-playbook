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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 45 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| escape, many matches | `text.translate(table)` | 24.1 µs ±14%, baseline | 30.2 µs ±30%, baseline | 24.9 µs ±21%, baseline |
| escape, many matches | `html.escape(text), five .replace() calls` | 8.45 µs ±16%, 2.85× faster | 9.04 µs ±21%, 3.34× faster | 8.9 µs ±22%, 2.79× faster |
| escape, many matches | `markupsafe.escape(text)` | 4.41 µs ±21%, 5.45× faster | 4.73 µs ±17%, 6.38× faster | 4.36 µs ±12%, 5.70× faster |
| escape, many matches | `pattern.sub(function, text)` | 65.5 µs ±21%, 2.72× slower | 62.8 µs ±31%, 2.08× slower | 70.9 µs ±26%, 2.85× slower |
| escape, one match near the start | `text.translate(table)` | 14.4 µs ±28%, baseline | 12.1 µs ±4%, baseline | 14.5 µs ±25%, baseline |
| escape, one match near the start | `html.escape(text), five .replace() calls` | 3.25 µs ±22%, 4.44× faster | 2.9 µs ±15%, 4.16× faster | 2.93 µs ±15%, 4.93× faster |
| escape, one match near the start | `markupsafe.escape(text)` | 1.95 µs ±18%, 7.37× faster | 1.9 µs ±16%, 6.36× faster | 1.8 µs ±18%, 8.06× faster |
| escape, no match | `text.translate(table)` | 1.46 µs ±28%, baseline | 1.03 µs ±12%, baseline | 1.39 µs ±26%, baseline |
| escape, no match | `html.escape(text), five .replace() calls` | 3.03 µs ±15%, 2.08× slower | 2.83 µs ±11%, 2.75× slower | 3.07 µs ±16%, 2.21× slower |
| escape, no match | `markupsafe.escape(text)` | 1.14 µs ±3%, within noise | 1.37 µs ±22%, within noise | 1.35 µs ±19%, within noise |
| escape, no match, French | `text.translate(table)` | 15.7 µs ±26%, baseline | 12.9 µs ±10%, baseline | 17 µs ±24%, baseline |
| escape, no match, French | `html.escape(text), five .replace() calls` | 2.09 µs ±14%, 7.52× faster | 2.28 µs ±18%, 5.66× faster | 2.13 µs ±22%, 8.01× faster |
| escape, no match, French | `markupsafe.escape(text)` | 1.3 µs ±18%, 12.03× faster | 1.2 µs ±15%, 10.76× faster | 1.4 µs ±15%, 12.18× faster |
| delete five vowels | `text.translate(table)` | 2.69 µs ±9%, baseline | 2.83 µs ±12%, baseline | 2.4 µs ±18%, baseline |
| delete five vowels | `five .replace() calls` | 7.29 µs ±16%, 2.71× slower | 6.92 µs ±15%, 2.44× slower | 6.76 µs ±20%, 2.82× slower |
| delete five vowels, French | `text.translate(table)` | 16.3 µs ±5%, baseline | 16.2 µs ±5%, baseline | 20.1 µs ±17%, baseline |
| delete five vowels, French | `five .replace() calls` | 6.53 µs ±15%, 2.49× faster | 5.91 µs ±5%, 2.74× faster | 6.21 µs ±16%, 3.23× faster |

## Sources

- [`str.translate`](https://docs.python.org/3.15/builtins/stdtypes.html#str.translate), [`str.replace`](https://docs.python.org/3.15/builtins/stdtypes.html#str.replace)
- [`html.escape`](https://docs.python.org/3.15/library/html.html#html.escape), [MarkupSafe](https://pypi.org/project/MarkupSafe/)
- [The fast path of `translate`](https://github.com/python/cpython/blob/3.15/Objects/unicodeobject.c), in `_PyUnicode_TranslateCharmap`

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 6 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| escape, many matches | `text.translate(table)` | 21.9 µs ±2%, baseline | 24.6 µs ±25%, baseline | 20.7 µs ±0%, baseline |
| escape, many matches | `html.escape(text), five .replace() calls` | 7.14 µs ±2%, 3.07× faster | 7.17 µs ±1%, 3.43× faster | 7.41 µs ±0%, 2.80× faster |
| escape, many matches | `markupsafe.escape(text)` | 3.81 µs ±2%, 5.75× faster | 3.8 µs ±1%, 6.46× faster | 3.56 µs ±1%, 5.82× faster |
| escape, many matches | `pattern.sub(function, text)` | 50.4 µs ±1%, 2.29× slower | 46.1 µs ±5%, 1.87× slower | 49.9 µs ±1%, 2.41× slower |
| escape, one match near the start | `text.translate(table)` | 11.8 µs ±1%, baseline | 12 µs ±12%, baseline | 12.6 µs ±0%, baseline |
| escape, one match near the start | `html.escape(text), five .replace() calls` | 2.77 µs ±1%, 4.25× faster | 2.94 µs ±16%, 4.08× faster | 2.73 µs ±0%, 4.61× faster |
| escape, one match near the start | `markupsafe.escape(text)` | 1.78 µs ±0%, 6.61× faster | 1.74 µs ±1%, 6.89× faster | 1.7 µs ±5%, 7.40× faster |
| escape, no match | `text.translate(table)` | 960 ns ±1%, baseline | 992 ns ±15%, baseline | 1.05 µs ±1%, baseline |
| escape, no match | `html.escape(text), five .replace() calls` | 2.73 µs ±12%, 2.85× slower | 2.71 µs ±13%, 2.73× slower | 2.66 µs ±0%, 2.53× slower |
| escape, no match | `markupsafe.escape(text)` | 1.1 µs ±1%, 1.15× slower | 1.07 µs ±1%, within noise | 1.08 µs ±0%, 1.03× slower |
| escape, no match, French | `text.translate(table)` | 12.3 µs ±1%, baseline | 12.3 µs ±1%, baseline | 13.5 µs ±1%, baseline |
| escape, no match, French | `html.escape(text), five .replace() calls` | 1.84 µs ±2%, 6.69× faster | 1.8 µs ±0%, 6.83× faster | 1.81 µs ±0%, 7.41× faster |
| escape, no match, French | `markupsafe.escape(text)` | 1.1 µs ±1%, 11.19× faster | 1.07 µs ±0%, 11.54× faster | 1.08 µs ±0%, 12.40× faster |
| delete five vowels | `text.translate(table)` | 2.45 µs ±0%, baseline | 2.47 µs ±1%, baseline | 2.21 µs ±1%, baseline |
| delete five vowels | `five .replace() calls` | 6.32 µs ±0%, 2.58× slower | 6.33 µs ±2%, 2.56× slower | 6.18 µs ±6%, 2.80× slower |
| delete five vowels, French | `text.translate(table)` | 15.7 µs ±1%, baseline | 16.1 µs ±8%, baseline | 16.4 µs ±0%, baseline |
| delete five vowels, French | `five .replace() calls` | 5.87 µs ±3%, 2.67× faster | 5.86 µs ±2%, 2.74× faster | 5.59 µs ±1%, 2.93× faster |

## Sources

- [`str.translate`](https://docs.python.org/3.15/builtins/stdtypes.html#str.translate), [`str.replace`](https://docs.python.org/3.15/builtins/stdtypes.html#str.replace)
- [`html.escape`](https://docs.python.org/3.15/library/html.html#html.escape), [MarkupSafe](https://pypi.org/project/MarkupSafe/)
- [The fast path of `translate`](https://github.com/python/cpython/blob/3.15/Objects/unicodeobject.c), in `_PyUnicode_TranslateCharmap`

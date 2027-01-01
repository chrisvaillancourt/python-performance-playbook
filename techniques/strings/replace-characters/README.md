# Use `translate` to delete many characters from ASCII text, and `.replace()` otherwise

`str.translate` is fast only for ASCII text in which each character is deleted or becomes one other ASCII character. There, deleting all 32 punctuation characters was @@default: delete all punctuation / text.translate(table)@@ than with 32 `.replace()` calls, and deleting five vowels @@default: delete five vowels / text.translate(table)@@. But a single curly quote is enough to take a text out of ASCII. Then `translate` was @@default: delete all punctuation, not ASCII / text.translate(table)@@, even for all the punctuation.

For a few rare characters that each become one other, `.replace()` is the better choice in any text. Turning tabs and line breaks into spaces was @@default: tabs and line breaks to spaces / text.translate(table)@@ with `translate` than with three `.replace()` calls.

Escaping doesn't fit `translate`, because `&` becomes `&amp;`. From the first such character on, it takes its slow path. With about four of them in 1,500 characters, it was @@default: escape, few matches / text.translate(table)@@ than `html.escape`, which is a chain of five `.replace()` calls.

The package `markupsafe`, which Jinja uses, isn't faster than `html.escape`. It was @@default: escape, few matches / markupsafe.escape(text)@@ for the same texts, and @@default: escape, 30 characters / markupsafe.escape(text)@@ for 30 characters.

```python
page = f'<a title="{html.escape(title)}">'  # also escapes quotes, which an attribute needs

NO_PUNCTUATION = str.maketrans("", "", string.punctuation)  # once, at module level
words = text.translate(NO_PUNCTUATION).split()

line = line.replace("\r", " ").replace("\n", " ")
field = field.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")
```

## Use it when

- `translate`: you delete many different characters, and the texts are ASCII. Make the table with three arguments, as above. With a dict such as `{"!": ""}`, `translate` takes its slow path.
- `html.escape`: you put text into HTML. In a chain of your own it is easy to forget the quotes.
- Chained `.replace()`: you have other escapes, text in any language, or only a few characters to replace.

## Don't use it when

- One replacement produces text that a later `.replace()` would change. Replace the escape character first, such as the backslash above. With `translate` the order doesn't matter.
- `.replace()`: there are dozens of characters. Each call is another pass over the text.
- `html.escape`: the text goes into a `<script>`, a style or the address of a link. Escaping HTML doesn't make it safe there.
- `markupsafe`: you only want to be faster. It returns `Markup`, a string that escapes everything you add to it. That protection is the reason to use it.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 60 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| escape, few matches | `html.escape(text), five .replace() calls` | 277 µs ±1%, baseline | 275 µs ±4%, baseline | 273 µs ±1%, baseline |
| escape, few matches | `markupsafe.escape(text)` | 432 µs ±0%, 1.56× slower | 438 µs ±7%, 1.59× slower | 427 µs ±1%, 1.56× slower |
| escape, few matches | `text.translate(table)` | 743 µs ±1%, 2.69× slower | 749 µs ±3%, 2.72× slower | 766 µs ±1%, 2.80× slower |
| escape, many matches | `html.escape(text), five .replace() calls` | 465 µs ±0%, baseline | 459 µs ±1%, baseline | 464 µs ±10%, baseline |
| escape, many matches | `markupsafe.escape(text)` | 606 µs ±0%, 1.30× slower | 610 µs ±3%, 1.33× slower | 599 µs ±2%, 1.29× slower |
| escape, many matches | `text.translate(table)` | 2.49 ms ±0%, 5.35× slower | 2.47 ms ±1%, 5.40× slower | 2.55 ms ±6%, 5.49× slower |
| escape, no match | `html.escape(text), five .replace() calls` | 270 µs ±5%, baseline | 262 µs ±1%, baseline | 270 µs ±5%, baseline |
| escape, no match | `markupsafe.escape(text)` | 367 µs ±1%, 1.36× slower | 361 µs ±1%, 1.38× slower | 368 µs ±5%, 1.36× slower |
| escape, no match | `text.translate(table)` | 227 µs ±4%, 1.19× faster | 218 µs ±3%, 1.20× faster | 240 µs ±8%, within noise |
| escape, 30 characters | `html.escape(text), five .replace() calls` | 16.2 µs ±1%, baseline | 13.1 µs ±2%, baseline | 16.4 µs ±0%, baseline |
| escape, 30 characters | `markupsafe.escape(text)` | 21.6 µs ±1%, 1.33× slower | 19.7 µs ±3%, 1.51× slower | 24.2 µs ±2%, 1.47× slower |
| escape, 30 characters | `text.translate(table)` | 18.7 µs ±4%, 1.15× slower | 17.9 µs ±3%, 1.37× slower | 19.9 µs ±2%, 1.21× slower |
| delete all punctuation | `.replace() for each character` | 1.97 ms ±1%, baseline | 1.95 ms ±2%, baseline | 1.91 ms ±1%, baseline |
| delete all punctuation | `text.translate(table)` | 351 µs ±9%, 5.62× faster | 337 µs ±2%, 5.78× faster | 324 µs ±1%, 5.91× faster |
| delete all punctuation, not ASCII | `.replace() for each character` | 1.58 ms ±7%, baseline | 1.53 ms ±3%, baseline | 1.56 ms ±17%, baseline |
| delete all punctuation, not ASCII | `text.translate(table)` | 2.57 ms ±1%, 1.62× slower | 2.57 ms ±0%, 1.68× slower | 2.65 ms ±1%, 1.70× slower |
| delete five vowels | `.replace() for each character` | 881 µs ±1%, baseline | 886 µs ±4%, baseline | 873 µs ±1%, baseline |
| delete five vowels | `text.translate(table)` | 666 µs ±7%, 1.32× faster | 651 µs ±1%, 1.36× faster | 604 µs ±2%, 1.45× faster |
| tabs and line breaks to spaces | `.replace() for each character` | 36.1 µs ±2%, baseline | 34.9 µs ±1%, baseline | 35 µs ±2%, baseline |
| tabs and line breaks to spaces | `text.translate(table)` | 214 µs ±1%, 5.94× slower | 213 µs ±2%, 6.09× slower | 221 µs ±1%, 6.33× slower |

Each run handles 100 different pieces of Python's documentation with 1,500 characters. With few matches, a piece has about 4 characters to escape, and with many about 76. The quotes were removed first, because `html.escape` and `markupsafe` write them in different ways.

## Sources

- [`str.translate`](https://docs.python.org/3.15/builtins/stdtypes.html#str.translate), [`str.replace`](https://docs.python.org/3.15/builtins/stdtypes.html#str.replace)
- [`html.escape`](https://docs.python.org/3.15/library/html.html#html.escape), [MarkupSafe](https://pypi.org/project/MarkupSafe/)
- [The fast path of `translate`](https://github.com/python/cpython/blob/3.15/Objects/unicodeobject.c), in `_PyUnicode_TranslateCharmap`

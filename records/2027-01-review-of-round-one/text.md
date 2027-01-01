# Review of strings, bytes and old-advice

CPython 3.15.3, default build unless noted, on the shared 4-core VM. Variants took turns, and the times are the best of 5 to 15 rounds. Every "confirmed" timing was seen in two separate runs. Scripts are in `SCRATCH/reviews/text/`. Run them there with `uv run --no-project -q -p 3.15+gil python <script>`, adding `--with markupsafe`, `numpy`, `pybase64` or `google-re2` where the script imports it.

## Wrong or unsafe to follow

### 1. regex-backtracking: the "safe" and "best" patterns still hang a worker with `search()`

- **Where:** `strings/regex-backtracking`: "With possessive quantifiers it took 165 ns", `safe = ...`, `best = ...`, "The text comes from users. A pattern like this lets one request block a worker for minutes." GUIDE.md line 155: "Exponential time becomes linear".
- **Problem:** bench.py calls only `fullmatch()`, which tries one start position, although its docstring says "Search text". With `search()`, `findall()` or `sub()`, the engine starts again at every character, so both recommended patterns take quadratic time. Someone who fixes a denial-of-service hole this way still has one. No row varies the length, so the table doesn't show "linear" either.
- **Evidence** (`regex.py`, `redos.py`, `re2b.py`), text without a match:

  | Text | Method | possessive ("safe") | single ("best") |
  |---|---|---|---|
  | 100,000 letters + `!` | `fullmatch` | 0.2 ms | 0.3 ms |
  | 10,000 letters + `!` | `search` | 94–99 ms | 133–135 ms |
  | 20,000 letters + `!` | `search` | 414–436 ms | 531–558 ms |
  | 50,000 letters + `!` | `search` | 2.8 s | 3.1 s |
  | 51,300 characters of plain words | `search` | 6.9 s | 4.6 s |

  Twice the text takes four times as long. The 50,000-character rows are one run each; the smaller sizes were run twice. The package `google-re2` ran the *original* nested pattern over both 50,000-character texts in 0.10 ms.
- **Status:** confirmed.
- **Fix:** Add a case with `search()` at two lengths. Add to the note: "This makes one attempt linear. `search`, `findall` and `sub` make an attempt at every character, so a long text without a match still takes quadratic time: several seconds for 50 KB. For text from users, use `match` or `fullmatch`, limit the length, or use `google-re2`, which has no backtracking." GUIDE: "Exponential time becomes linear for `match` and `fullmatch`, and quadratic for `search`".

### 2. replace-characters: `translate` loses for rare characters and for any non-ASCII text

- **Where:** `strings/replace-characters`. Title: "Use `translate` for characters that are rare or deleted". Also "`translate`: you delete characters, swap single characters, or expect few matches" and "For deleting characters `translate` is the clear choice." GUIDE.md line 154: "Delete characters, or replace rare ones".
- **Problem:** The table has only *no* match and 385 matches, both in pure ASCII. "Rare" was never measured, and it is mostly wrong: after the first character with a longer replacement, `translate` handles the whole rest of the text on the slow path. A single non-ASCII character anywhere means the fast path isn't used at all, which also reverses the advice for deleting. Names, prose in most languages and curly quotes all count. The note mentions the ASCII fast path, but draws the opposite advice from it.
- **Evidence** (`translate.py`, `delete.py`), the note's 1,500-character text:

  | Case | `translate` | chained `.replace()` |
  |---|---|---|
  | escape, no match, ASCII (the note's case) | 0.93 µs | 2.07 µs |
  | escape, one `&` at the start | 13.5 µs | 2.6 µs, 5.2× faster |
  | escape, one `&` in the middle | 5.8 µs | 2.0 µs, 2.9× faster (one run) |
  | escape, one `&` at the end | 1.2 µs | 2.6 µs (one run) |
  | escape, no match, one `é` in the text | 13.4 µs | 2.5 µs, 5.3× faster |
  | delete five vowels, one `é` in the text | 17.2 µs | 7.8 µs, 2.2× faster |
  | delete five vowels, French text | 15.7 µs | 6.4 µs, 2.4× faster |
  | delete `\r`, none present, ASCII | 1.12 µs | 0.66 µs, 1.7× faster |

  Source: in `Objects/unicodeobject.c`, `_PyUnicode_TranslateCharmap` calls `unicode_fast_translate` once, and only `if (PyUnicode_IS_ASCII(input))`. After it gives up, the loop looks up every remaining character.
- **Status:** confirmed.
- **Fix:** Add the cases "one match near the start" and "non-ASCII text". Title: "Use `translate` to delete or swap several characters in ASCII text, and chained `.replace()` otherwise". GUIDE: "Delete or swap several characters in ASCII text | `text.translate(table)` | ... | The text may hold other characters, or a replacement is longer than one character: then chained `.replace()` was up to 5× faster".

### 3. replace-characters: the HTML example is unsafe in attributes, and the best tools are missing

- **Where:** the code line `text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")`.
- **Problem:** The line doesn't escape quotes, although the benchmarked chain does. In `<a title="...">`, the value `x" onclick="alert(1)` comes through unchanged (`misc.py`). The note names `html.escape` only as an aside. `markupsafe`, the package that Jinja uses, isn't mentioned, and it removes the need to choose.
- **Evidence** (`translate.py`):

  | Text | `translate` | chain | `html.escape` | `markupsafe.escape` |
  |---|---|---|---|---|
  | no match, ASCII (one run) | 0.93 µs | 2.07 µs | 2.60 µs | 1.07 µs |
  | no match, one `é` | 13.4 µs | 2.51 µs | 3.17 µs | 1.30 µs |
  | one `&` at the start | 13.4 µs | 2.57 µs | 3.22 µs | 2.06 µs |
  | many matches | 26.8 µs | 7.20 µs | 8.42 µs | 4.74 µs |

- **Status:** confirmed.
- **Fix:** Use `html.escape(text)` as the HTML example, and show the chain with characters that aren't HTML. Add `markupsafe.escape` and `html.escape` to bench.py. Say that `markupsafe` returns `Markup`, a subclass of `str` that escapes what is added to it, and writes `&#34;` for `"`.

### 4. regex-backtracking: `best` is not the same pattern

- **Where:** `best = re.compile(r"\w[\w\s]*:")  # no nested quantifier at all`, and "That is the best fix."
- **Problem:** The original allows one whitespace character between words. `best` allows any number. A reader who copies the rewrite into a validator accepts more than before, and the note doesn't say so.
- **Evidence** (`regex.py`): `"Host  name:"` with two spaces matches `best` but not `slow` or `safe`. Of all strings of up to 6 characters made from `a`, space and `:`, 12 differ.
- **Status:** confirmed.
- **Fix:** Use `\w++(?:\s\w++)*+\s?:`. It gave the same result and span as `slow` for every such string of up to 8 characters, with both `fullmatch` and `search` (`regex_fix.py`), and failed on 100,000 letters in 0.2 ms with `match`. Finding 1 applies to it too. Or keep `best` and say that it accepts several spaces.

### 5. methods-before-regex: two of the rewrites change the result

- **Where:** "And run it over the whole text instead of line by line", `value = line.partition("status=")[2].partition(" ")[0]`. GUIDE.md line 153, and rule 3 in "Rules in short".
- **Problem:** The benchmark hides both differences, because every line has exactly one match.
  - In a whole text, `\s` and `[^x]` run across line ends, `^` matches only once without `re.MULTILINE`, a line may give several results, and the results no longer say which line they came from.
  - For a line without the field, `partition` gives `""` where the pattern variant skips the line. It also takes everything up to the next space, not only digits.
- **Evidence** (`relines.py`):
  - `user=\s*(\w+)` on the lines `a user=` and `b user=bob`: `['bob']` line by line, `['b', 'bob']` over the whole text.
  - `^(\w+)`: `['a', 'b']` against `['a']`.
  - A line without `status=`: `['200', '', '404']` with `partition`, `['200', '404']` with `search`.
  - `status=200, next` gives `200,` with `partition`.
- **Status:** confirmed.
- **Fix:** Add to "Don't use it when": "You need to know which line a match came from, or the pattern has `\s`, `[^...]`, `^` or `$`, which behave differently in a text with several lines." Next to `partition`: "gives `""` when the field is missing". GUIDE line 153, Unless: "You need the line, or the pattern can match across lines".

### 6. formatting: leaving out `:d` changes the output or hides an error

- **Where:** the title "leave out `:d`", "A format code that changes nothing isn't free", "not {count:d}". GUIDE.md line 149.
- **Problem:** `:d` changes nothing only for a plain `int`. It is also a type check. The saving is 31 ns for each value.
- **Evidence** (`plus.py`): `True` gives `True` without the code and `1` with it. `3.0` gives `3.0` without it and `ValueError` with it.
- **Status:** confirmed.
- **Fix:** "For a plain `int`, `{n}` and `{n:d}` give the same text. Keep `:d` where a float or a bool must not slip through: it raises for `3.0` and writes `True` as `1`."

## Overstated: the ratio belongs to a narrower case

### 7. memoryview-slices: the ratios disappear when something is done with the pieces

- **Where:** "For 64 KiB pieces the view was 16.4× faster", "Use it when: You send, hash, write or parse pieces of several kilobytes". GUIDE.md line 156: "1.60× at 4 KiB, 16.4× at 64 KiB".
- **Problem:** The benchmark takes `len()` of each piece, so it times only the cut. For the uses that the note names, the copy is a small part of the work.
- **Evidence** (`views.py`), speedup with `memoryview`, two runs:

  | Work on each piece | 4 KiB | 64 KiB |
  |---|---|---|
  | `len` (the note) | 1.47× | 17.9× |
  | SHA-256 | 1.02–1.03× | 1.05–1.06× |
  | `zlib.crc32` | 1.05–1.06× | 1.05× |
  | `sendall` on a socket pair | 1.02–1.16× | 1.22–1.23× |
  | unbuffered write to a file | 1.05–1.06× | 1.41–1.43× |

  The buffer is also `bytes(n)`, memory that was never written. With random data, the `len` case at 64 KiB was 43× to 47×. So the 16.4× isn't a stable number for the cut alone either.
- **Status:** confirmed.
- **Fix:** Add cases with `hashlib.sha256(piece)` and a write, and fill the buffer with random bytes. GUIDE: "16.4× for the cut alone at 64 KiB. 1.05× if each piece is hashed, 1.4× if it is written to a file". The `sock.send` loop in the example does what `sock.sendall(data)` already does without a copy (and `sendall` was 1.14× to 1.19× faster, `send.py`). Show `sendall`, and keep the view for cases that need the loop.

### 8. binary-records: NumPy wins from about 50 records, not from "millions"

- **Where:** "There are millions of records and you calculate with them. `numpy.frombuffer(...)`", and "When all the values have one type, skip `struct`: `array("d", data)` summed 5,000 doubles in 23.5 µs".
- **Problem:** The note recommends `array` and `cast` for adding up 5,000 doubles and never measured NumPy, which is far ahead at that size.
- **Evidence** (`records.py`):
  - Sum of 5,000 doubles: `array` 23–37 µs, `memoryview.cast` 27–35 µs, `numpy.frombuffer(data).sum()` 1.5–1.6 µs.
  - Sum of one field of the note's 14-byte records, `iter_unpack` loop against NumPy: 10 records 0.49 against 1.02 µs, 50 records 2.07 against 1.03 µs, 5,000 records 194–235 against 3.3–4.0 µs (58×).
- **Status:** confirmed.
- **Fix:** Add a NumPy variant to both cases. Change the text to "You calculate with more than about 50 records and have NumPy: `numpy.frombuffer(data, dtype=...)` was about 15× faster than `array` for 5,000 doubles." Add it to the "Unless" cell in GUIDE.md line 158, which is empty.

### 9. binary-records: the 4.87× is against a strawman

- **Where:** "`Struct.iter_unpack` was 4.87× faster than slicing out each field and converting it." GUIDE.md line 158: "Decode fixed-size records | 4.87×".
- **Problem:** The baseline mixes `int.from_bytes` with `struct.unpack` for one field. Someone who knows `struct` already writes `struct.unpack("<IHd", data[a:b])` for each record. The GUIDE row gives the ratio without saying what it is against.
- **Evidence** (`records.py`): note's baseline 1,549 and 1,595 µs, `struct.unpack("<IHd", data[a:b])` 638 and 665 µs, `RECORD.iter_unpack` 304 and 320 µs. So the gain is 2.1×.
- **Status:** confirmed.
- **Fix:** Add `struct.unpack("<IHd", data[a:b])` as the baseline, and use its ratio (about 2.1×) in GUIDE.md.

### 10. text-encodings: the code shown gives away most of the 12.5×

- **Where:** `text = pybase64.b64encode(data).decode()  # a package, with the same functions`. GUIDE.md line 159: "12.5× and 13.9× for 64 KiB".
- **Problem:** The 12.5× was measured without `.decode()`, which copies and checks the whole result. `pybase64.b64encode_as_string(data)` returns a `str` at almost full speed, and the note doesn't mention it. Files in JSON, the note's own example, need a `str`.
- **Evidence** (`strout.py`, `b64.py`), bytes to `str`, against `base64.b64encode(data).decode()`: for 64 KiB `pybase64...decode()` was 2.4× faster in two runs (4.3× in a third script), and `b64encode_as_string` 16×. For 1 MiB 1.8–1.9× against 10–11×.
- **Status:** confirmed.
- **Fix:** `text = pybase64.b64encode_as_string(data)`, and measure this variant.
- **Also:** `text = base64.b64encode(data, wrapcol=76)` gives `bytes`, not text (`b64.py`). Add `.decode()`.

### 11. build: the 2.12× needs pieces that already exist

- **Where:** "Collecting the pieces in a list and joining them was 2.12× faster than `text += piece`". GUIDE.md line 150: "2.12×".
- **Problem:** The loop only hands over ready strings. But in that case the note itself recommends plain `"".join(pieces)`. The list of parts is for a loop that *makes* the pieces, as in the note's `parts.append(render(row))`, and there the gain is small even for the cheapest piece. `join` saves about 15 ns for each piece.
- **Evidence** (`small_again.py`, `build.py`), 1,000 pieces: ready pieces 1.91–1.93×. `f"{a}\n"` 1.13–1.18×. `f"{a},{b:.2f}\n"` 1.14–1.16×, and 1.05× on the free-threaded build.
- **Status:** confirmed.
- **Fix:** Add a case that formats each piece. GUIDE: "About 1.15× when the loop makes the pieces, 10.2× if they are in a list already: then `join` them directly".

### 12. build: "a local variable" is too wide, and `+=` is still a trap in several functions

- **Where:** "`+=` on a local variable no longer copies the whole text each time", "An attribute doesn't get that treatment", "It isn't a trap any more." GUIDE.md line 244: "Not for a local variable".
- **Problem:** The fast path needs a plain local that no inner function uses, and a statement of the form `text += piece`. Globals, `nonlocal` names, locals that a nested function or lambda reads, and `text = text + piece + "\n"` all copy everything at each step. The note names only the attribute.
- **Evidence** (`build.py`), 10,000 pieces, one of two similar runs: plain local 0.37 ms. Attribute 11.7 ms, local that a lambda reads 11.8 ms, `nonlocal` 12.0 ms, global 12.0 ms, `text = text + piece + "\n"` 29.7 ms (against 0.55 ms for `text += piece + "\n"`). The same on the free-threaded build.
- **Status:** confirmed.
- **Fix:** "This works only for a plain local variable and `text += piece`. Attributes, globals, `nonlocal` names, variables that an inner function uses, and `text = text + a + b` copy everything at every step." GUIDE line 244: "Not for a plain local variable that no inner function uses".

### 13. methods-before-regex: `in` is faster only for short strings

- **Where:** "`in` was 2.34× faster than a compiled pattern for finding fixed text". GUIDE.md line 152.
- **Problem:** Most of the gain on 80 characters is the cost of the method call. On longer text it depends on the needle.
- **Evidence** (`longin.py`), time of `pattern.search` divided by time of `in`, two runs. `"ERROR"`: 2.0–2.1 at 80 characters, 0.84 at 1,000, 0.75 at 10,000 and more (so `in` is slower). `"status=500"`: 2.7 at 80, 1.7–2.1 above.
- **Status:** confirmed that the ratio doesn't carry over to text of 1,000 characters or more. That `in` is slower there is 1.3×, so measure it properly before stating it.
- **Fix:** Add a case with one long text. Write "for lines of 80 characters" next to the ratio, also in GUIDE.md.

### 14. small-idioms: `x * x` saves far more with floats

- **Where:** "`x * x` beats `x**2` by 1.41×", "Each of the first three saves between 6 and 14 nanoseconds."
- **Problem:** Only small integers were measured, but the advice is for "a numeric loop with `** 2`" and areas, which mostly hold floats.
- **Evidence** (`idioms.py`): floats 2.26× and 2.38×, about 25 ns for each item. Integers 1.45×.
- **Status:** confirmed. The advice is right and the gain is understated.
- **Fix:** Add a float case, and correct the range of 6 to 14 ns.

### 15. append-loops: sets and dicts behave differently from lists

- **Where:** "The loop only builds a list, set or dict. The comprehension is shorter as well as faster."
- **Problem:** Only lists were measured.
- **Evidence** (`idioms.py`), 1,000 strings: a set comprehension was 1.80× and 1.81× faster than `add` in a loop. A dict comprehension was 1.03× and 1.04× faster, which is no difference.
- **Status:** confirmed for the set. For the dict, "no difference" is a suspicion to be measured.
- **Fix:** Add both cases, or limit the sentence to lists.

### 16. GUIDE.md line 157: the 9.41× for `take_bytes()` has no size

- **Where:** "Turn a `bytearray` into `bytes` | 9.41×, and 1.70× on an M3 Max". The note says 1 MiB, the row doesn't.
- **Evidence** (`small_again.py`), same benchmark with smaller chunks: 256 bytes 1.09–1.10×, 4 KiB 1.14×, 64 KiB 1.98–1.99×, 1 MiB 12×.
- **Status:** confirmed.
- **Fix:** "9.41× for 1 MiB, and 1.70× on an M3 Max. Little for a few KiB". Add a smaller size to bench.py.

## Suspicions to be measured (effects under 1.5×)

### 17. hoisted-methods: the heading covers all methods, but only `list.append` was measured

- **Where:** the title "Stop hoisting bound methods out of loops", "You find hoisted methods in a hot loop. Put the method call back", and GUIDE.md rule 5, "Don't hoist methods". The table row in "Advice to drop" correctly says "for `append`".
- **Problem:** `list.append` has an instruction of its own, `CALL_LIST_APPEND`. Most methods don't.
- **Evidence** (`hoist.py`), default build, the *hoisted* version was faster by: `random.random` 1.22× in both runs, `dict.get` 1.10× and 1.25×, `pattern.search` 1.08× and 1.06×, `set.add` 1.05× and 1.04×. It was slower for `self.items.append` (0.91×, 0.89×) and a Python method (0.94×, 0.93×).
- **Status:** suspicion.
- **Fix:** Measure `dict.get` and `set.add` with `bench.py`. Otherwise say "for `list.append`" in the title and the first sentence, and "for other built-in methods hoisting still saves a little".

### 18. local-copies: "remove `_sqrt = math.sqrt` and `len = len`" was not measured

- **Where:** "You find `len = len` or `_sqrt = math.sqrt` in a signature or at the top of a function. Remove it." GUIDE.md line 243: "Copy globals and built-ins into locals | No difference".
- **Problem:** The benchmark reads one global integer. `math.sqrt` is a global *and* an attribute lookup on each pass, and `len` is a built-in.
- **Evidence** (`hoist.py`), default build: the local copy was 1.17× and 1.16× faster for `math.sqrt`, and 1.10× and 1.11× for `len`. A global float: 1.10× in both runs (`idioms.py`).
- **Status:** suspicion.
- **Fix:** Add `math.sqrt(x)` and `len(x)` cases, or drop these two examples and "and built-ins" from the GUIDE row.

### 19. formatting: for two strings `+` is faster than an f-string

- **Where:** GUIDE.md line 149: "Join a few strings with `+` | An f-string | 1.98×".
- **Problem:** The 1.98× is for five parts. The ratio falls with the number of parts, and turns around at two.
- **Evidence** (`plus.py`), speedup of the f-string, two runs: five parts 1.88–1.89×, four 1.56–1.59×, three 1.37–1.39×, two 0.85× (`a + b`), 0.87× (`"/" + name`) and 0.85× (`name + ".txt"`).
- **Status:** confirmed that 1.98× doesn't hold for "a few" strings. The reversal at two is 1.15×, a suspicion.
- **Fix:** "Join four or more strings with `+` | 1.98× for five parts". Add a case with two parts.

### 20. small-idioms: `enumerate` against indexing depends on the loop body

- **Where:** "The fourth is false: `enumerate(xs)` was 1.11× slower". GUIDE.md line 247.
- **Problem:** The body uses the item once. Each further use of `xs[i]` is another lookup, and the loss disappears.
- **Evidence** (`idioms.py`), speed of `enumerate` relative to `range(len(xs))`: item used once 0.95 and 0.92. Used twice 1.06 and 1.02 at 1,000 items, 1.00 and 1.02 at 100,000.
- **Status:** suspicion.
- **Fix:** Say "when the loop uses the item once", and add a case that uses it twice.

## Notes without findings

Every note assigned has at least one. For `take-bytes`, the only finding is the missing size in its GUIDE.md row (16). The note itself held up, including its example that takes lines off the front, which was 2.5× faster than `bytes(b[:i]); del b[:i]`. The advice in `hoisted-methods` is right for `list.append`, the only case it measured.

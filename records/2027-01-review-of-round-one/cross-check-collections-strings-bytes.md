I checked 29 notes and have 15 findings. Three matter most: two conclusions rest on benchmarks that time the same input over and over, and one recommendation was never measured. Nothing in the repository was changed.

My timings are quick runs (best of 5 to 9) on a 2.1 GHz Xeon with CPython 3.15.3, and 3.14.11 where named. Treat them as proof of direction. Numbers for the notes have to come from `scripts/bench.py`. My scripts are in `SCRATCH/cross/b/`.

## A. Makes a reader do the wrong thing

### 1. strings/replace-characters: `markupsafe` is slower, not 1.9 to 2.5× faster

**Sentence:** "`markupsafe.escape`: you escape a lot of HTML. This package, which Jinja uses, was about 1.9× faster than `html.escape` with many matches and about 2.5× with none." The guide row "Escape HTML" says the same.

**What is wrong:** `bench.py` escapes one text again and again, and that text is a 19- or 30-character phrase repeated. With different texts, the result turns around.

**Evidence:**

`t20.py` cuts pieces of 1,000 characters from `Doc/whatsnew/3.15.rst`. Two runs on the default build, one on FT and one with the JIT agree:

| Different texts | `html.escape` | `markupsafe` | Ratio |
|---|---|---|---|
| 1 | 2,359 ns | 2,010 ns | markupsafe 1.17× faster |
| 16 | 2,381 ns | 3,148 ns | 1.3× slower |
| 64 | 2,372 ns | 4,114 ns | 1.7× slower |
| 150 | 1,848 ns | 3,166 ns | 1.7× slower |

- **Short strings:** it is slower at 8 to 40 characters in every case, 0.67 to 0.82× (`t16.py`, `t17.py`), because it makes a `Markup` object.
- **Random words** (`t21.py`): 0.69 to 1.02×.
- **Your own text `MANY`:** I get 1.87×, so the setup agrees with yours.
- **Likely cause:** the processor learns the branches of a repeated text. I didn't prove that.

**Replacement for the bullet** (fill in the numbers from a new run):
> - `html.escape`: you put text into HTML. In a chain of your own it is easy to forget the quotes. The package `markupsafe` isn't faster: with a different text in each call it was level at best, and slower for short strings.

Keep the `Markup` bullet under "Don't use it when". It is a reason of its own.

**Replacement for the guide row:**
- cell 2: `` [`html.escape`](README.md) ``
- cell 3: `` `translate` was 3.07× slower with many matches, 4.25× with one near the start ``

**Benchmark fix:** time a loop over about 100 different texts. Random words are enough, as in `texts()` in `t21.py`.

### 2. strings/replace-characters: "swap characters" was never measured, and there `.replace()` usually wins

**Sentences:**
- The heading: "Use `translate` to delete or swap characters in ASCII text".
- The bullet: "you delete or swap several characters, and the texts are ASCII".
- The guide row: "Delete or swap several characters in ASCII text … 2.58× for five vowels".

**Evidence, replacing one character by one other** (`t4.py`, `t14.py`, `t19.py`, `t21.py`). `.replace()` is much cheaper when the characters are rare:

| Job | Length | Result |
|---|---|---|
| tab, CR and LF to a space, real prose | 1,500 | `.replace()` 7× faster |
| the same | 200 | 8× faster |
| the same | 40 | 4× faster |
| five punctuation characters to `_` | 1,500 | `.replace()` 6× faster |
| the same | 100 | 2.5× faster |
| five vowels to `*` | 1,500 | `translate` 3.5 to 3.8× faster |
| the same | 100 | `.replace()` 1.3× faster |

**Evidence, deleting five vowels.** The 2.58× also comes from the repeated phrase:
- Different pieces of real prose at 1,000 to 1,500 characters: 1.2 to 1.4×, and 0.94× in one JIT run.
- Real prose at 40 to 200 characters: 0.8 to 0.95×, so `.replace()` wins.
- Random words: 1.2 to 1.9×.

**Evidence, where `translate` is really strong:** deleting 32 punctuation characters was 12 to 13× faster at 1,500 characters, 4 to 5× at 100 and 6× at 20.

**Replacement texts** (new cases needed: delete many characters, and replace rare characters one for one):
- Heading: "Use `translate` to delete many different characters from ASCII text, and `.replace()` otherwise"
- Bullet: "`translate`: you delete many different characters, such as all punctuation, or characters that are everywhere in a long text, and the texts are ASCII."
- Bullet: "Chained `.replace()`: other escapes, text in any language, and a few rare characters that each become one other, such as tabs and line breaks."
- Guide row: "Delete many different characters from ASCII text", with the ratio from the new case.

**First sentence of the note:** "`str.translate` is fast only for ASCII text in which each character becomes at most one other." The new character must be ASCII too. The source has `if (replace > 127) goto exit` in `unicode_fast_translate_lookup`. Mapping `e` to `é` took 13.2 µs, and ASCII to ASCII 1.1 µs.
> `str.translate` is fast only for ASCII text in which each character is deleted or becomes one other ASCII character. Delete with `str.maketrans("", "", "aeiou")`. A dict such as `{"a": ""}` takes the slow path.

The dict with `""` was 4.8× slower (`t13.py`).

### 3. collections/top-k: "sort if you have only hundreds of items" is wrong

**Sentences:**
- "for 10 of 100 `nlargest` was 2.49× slower".
- "So use `sorted()` if you have only hundreds of items, or want more than about a tenth of them."
- Guide: "There are only hundreds of items, or you want more than a tenth of them".

**What is wrong:** the case sorts the same small list every time, which flatters `sorted`.

**Evidence** (`t23.py`, the largest 10; FT about the same, and the JIT favors `nlargest` a little more):

| Items | One list again and again | Different lists | Different lists, with `key` |
|---|---|---|---|
| 50 | 0.24× | 0.54× | 0.65× |
| 100 | 0.37× | 0.91× | 0.96× |
| 200 | 0.60× | 1.50× | 1.37× |
| 300 | 0.74× | 1.96× | 1.66× |
| 500 | 1.03× | 2.72× | 2.05× |
| 1,000 | 2.69× | 4.04× | 2.56× |

At 10,000 items it makes no difference (8.5× and 8.6×).

**Replacement texts:**
- Note: "The gain shrinks with the size: for 10 of 100 the two were about level, and below that sorting was faster." Then: "So use `sorted()` if you have about a hundred items or fewer, or want more than about a tenth of them."
- Guide: "There are about a hundred items or fewer, or you want more than a tenth of them".
- Benchmark: loop over `[NUMBERS[i : i + size] for i in range(0, 10_000, size)]`, and add a case for 300.

### 4. collections/flatten: the advice for Python before 3.15 uses timings from 3.15

**Sentence:** "Before 3.15, `out.extend(xs)` in a loop is the best choice. It was 1.42× faster … but 1.33× slower for lists with a single item. The usual recommendation, `list(chain.from_iterable(lists))`, gained next to nothing for lists of 3".

**Evidence** (`t5.py`, three runs on 3.14.11 that agree). The ratios are against the nested comprehension, which took about 265 µs on 3.14 and about 157 µs on 3.15 for lists of 1:

| Lists of | `extend` | `+=` | `chain` |
|---|---|---|---|
| 1 | 1.24× | 1.37× | 1.21× |
| 3 | 1.7× | 1.9× | 1.33× |
| 100 | 5.7× | 5.7× | 1.5× |

So on 3.14 nothing was slower than the nested comprehension, not even for single items.

**Replacement:**
> The best choice without the new syntax is `out.extend(xs)` or `out += xs` in a loop. On 3.15, `extend` was 1.42× faster than the nested comprehension for lists of 3 and 5.86× for lists of 100, but 1.33× slower for lists with a single item. On 3.14, where the nested comprehension is slower, it won there too.

The last sentence needs a run with `BUILDS = ["py314", …]`. Without one, say: "These ratios are from 3.15. They weren't measured on older versions."

### 5. strings/methods-before-regex: `findall` also changes the result when a line matches twice

**Sentence:** the `findall` bullet under "Don't use it when". It leaves out the most common difference.

**Evidence:**
- `re.findall(r"status=(\d+)", "status=1 status=2\n")` gives `['1', '2']`. `search` for each line gives only the first.
- `\D` and `\W` run into the next line too: `re.findall(r"id\D*(\d+)", "id=\nport 5")` gives `['5']`.

**Replacement:**
> - `findall`: you need to know which line a match came from, or only want the first match of each line. Also not if the pattern has `\s`, `\D`, `\W` or `[^...]`, which run on into the next line: `user=\s*(\w+)` finds a wrong value after an empty `user=`. `^` and `$` need `re.MULTILINE`.

**Guide row:** "You need to know the line of each match, or only want the first one in a line, or the pattern has `\s`, `\D`, `\W` or `[^...]`, which run on into the next line. …"

### 6. collections/aggregation, guide.toml, row "Use `any(... for ...)` where nothing matches"

**Cell:** "It isn't hot, or the match comes early".

**What is wrong:** an early match is no reason against the loop. In the table, `any` was still 1.48× slower with the match at item 1,001. In the note, that exception belongs to `min`.

**Replacement:** "It isn't hot".

## B. Wrong or misleading facts

### 7. strings/build: `text = text + piece` is fast too

**Sentence:** "only in one case: a plain local variable and the form `text += piece`. … Everything else copies the whole text at every step."

**Evidence** (`t8.py`, 10,000 pieces): `text += p` took 342 µs, `text = text + p` 377 µs, and `text = text + p + "\n"` 23,819 µs.

**Replacement:** "but only in one case: a plain local variable that gets one piece in each statement, as in `text += piece`."

### 8. collections/missing-keys

- **`sentinel()`:** "Pass a `sentinel()` (new in 3.15) as the default." The call without an argument raises `TypeError: sentinel() takes exactly 1 positional argument (0 given)`. Replacement: "Pass `sentinel("MISSING")` (new in 3.15) as the default."
- **Age of the table:** it is from 2026-12-30 and has no count of noisy timings, because this note wasn't measured again. My run (`t11.py`, `t24.py`) confirms its ratios, also with keys missing at random.

### 9. collections/memory-order

**Sentence:** "Earlier runs gave 7× to 9.6× for adding up while reading, and 6.91× for a million records in random order."

**Evidence:** `records/2026-12-round-two/results/collections-memory-order.md` has three runs, with 6.28×, 7.03× and 6.91× for the second number.

**Replacement:** "… and 6.3× to 7× for a million records in random order."

### 10. strings/formatting

**Sentence:** "For text with an integer and a rounded float it was level with `%` formatting. `str.format` … was 1.08× slower."

**Evidence:** in the other run (03:04Z, `runs/strings/formatting.jsonl`) the f-string was 1.10× slower than `%`, and level with `str.format` (259 and 257 µs).

**Replacement:** "For text with an integer and a rounded float it was level with `%` formatting in one run and 1.10× slower in another. `str.format`, which has to parse the format on every call, was 1.08× slower in both."

### 11. collections/queues, comment in the code

**Sentence:** "`for job in jobs:  # the same, but keeps all jobs`".

**What is wrong:** the loop also changes the caller's list. `deque(jobs)` doesn't. With two jobs, `len(jobs)` was 4 afterward (`t15.py`).

**Replacement:** `# the same, but adds all jobs to the list`

### 12. Ratios that depend on a regular pattern (direction holds)

- **membership, 10 strings:** the 4.38× needs values that alternate between present and absent. With random values I got 2.96×, where the same run gave 4.36× for the pattern. With two strings it was 1.13× in place of 1.46×.
- **sorted-lists, "about 1,000×":** this looks up the same ten values. With 2,000 different ones I got 583×, and 739× with ten.
- **Replacements:** "about 3 to 4× faster than a list with ten strings" and "hundreds of times faster", if a new run confirms them.

## C. Language

### 13. strings/regex-backtracking

`(a|a)*` has no neighbors, but alternatives.
> - A quantifier sits inside another one, or two neighbors or alternatives can match the same characters, as in `\s*\s*` or `(a|a)*`.

### 14. bytes/text-encodings

"The code must also be fast on older versions of Python. This holds for the standard library. `pybase64` was as fast on 3.14." is hard to follow.
> - The standard library: the code must also be fast on 3.14 or older. `pybase64` was as fast there.

### 15. Three smaller ones

- **membership:** "in the first case, and level in the second" refers to nothing clear. Replacement: "With two strings the set was 1.5 to 1.75× faster if the hashes were known, and level for strings just split."
- **generators, guide row:** "Memory matters for the consumer, as with `sum`". Replacement: "The consumer takes one item at a time, as `sum` does: there a generator saves memory".
- **replace-characters:** "There are dozens of characters to map." doesn't say what to avoid. Replacement: "Chained `.replace()`: there are dozens of characters. Each call is another pass over the text."

## Checked and found right

**Notes without findings:** batches-and-pairs, compact-numbers, frozendict, grouping, key-types, set-operations, sort-keys, binary-records, memoryview-slices, take-bytes, append-loops, hoisted-methods, local-copies, small-idioms.

**Numbers:** every ratio in the texts and `guide.toml` files of all 29 notes is in its table, or in the range of the two recorded runs. The exceptions are in 9 and 10.

**Facts checked in the source or by running code:**
- the type codes of `array`
- `wrapcol`, and base 32 and 85 written in C
- the hash that a tuple remembers (in 3.14, not in 3.13)
- `dictviews_sub` and the intersection of dict views
- the specialized instructions for `append`
- `take_bytes(n)`, which copies only the smaller part
- `BytesIO.getvalue` on 3.14
- possessive against nested patterns on all strings of up to 7 characters from a four-character alphabet

**Not verified:**
- The docs.python.org, PEP and PyPI links and their anchors work. github.com and numpy.org are blocked here, so I couldn't open those.
- I didn't repeat the M3 Max table, the socket snippets or the peak-memory tables.

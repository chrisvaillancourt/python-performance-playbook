# GUIDE.md: findings

Method: each row read against its linked note and table, the 914/68%/92% figures recomputed from runs/ (they are right), behavior checked with scripts on 3.15.3, versions and defaults checked against the 3.15 docs source. Rows that come from a `guide.toml` must be changed there. All ratios in my replacement texts are already in the linked note unless I say otherwise, so `tests/test_techniques.py` still passes.

## A. Makes a reader do the wrong thing

**A1. Rule 7: "Use threads for CPU work only on the free-threaded build."** Wrong for C code that releases the GIL, and it contradicts the note free-threaded-scaling ("Don't use it when ... Most of the time is spent inside C code that already releases the GIL, such as compression, hashing or NumPy"). Nothing else on the page says it. An agent would move compression or hashing into processes and pickle megabytes for it. Measured on the default build, 3.15.3, four threads against one: `zlib.compress` of 2 MB blocks 3.4 to 3.6× faster, `hashlib.sha256` of 8 MB blocks 2.5 to 2.7× faster.
Replace with:
> 7. **Use threads for CPU work in Python code only on the free-threaded build**, and give each thread its own data. Even reading shared floats, strings and handlers can make four threads slower than one. On the default build use processes or interpreters. C code that releases the GIL, such as `zlib`, `hashlib` and much of NumPy, runs in parallel in threads on every build.

And add a row to "Choose a build", above "Calculates with large arrays":
> | Spends its time in C code that releases the GIL, such as compression or hashing of large blocks | Default build with threads | They run in parallel there too, and nothing has to be pickled |

**A2. Row "Build a large structure that stays": "`gc.disable()`, load, `gc.enable()`, `gc.collect()`, `gc.freeze()`, all of them and in this order".** For a script that loads, computes and exits this throws most of the gain away. The note says "A program that ends soon needs neither of them" and gives about 2× for `gc.disable()` alone, and the case study got its 1.14× that way. The page never says it. One build in a fresh process here: 50,000 records 15 to 22 ms with GC, 8.5 to 12 ms with `gc.disable()` alone, 16 to 20 ms with the whole sequence. 1,000,000 records: 830 ms, 160 to 190 ms, 430 to 450 ms.
In techniques/interpreter/pause-gc/guide.toml, replace the Gain cell with:
> "In a script that ends soon, `gc.disable()` at the start is enough: about 2× for building 50,000 records. In a program that goes on, the whole sequence made later full collections 6.4 to 8× faster. The load itself then gained 1.2 to 1.3× for bare dicts and lists, FT 1.8 to 2.4×, and nothing clear with `json.loads`"

**A3. Row "Run a pattern on each line" -> `pattern.findall(text)`.** The exceptions leave out the two most common ways to get wrong results. (1) `^` and `$` match only at the ends of the whole text without `re.MULTILINE` (the note says so, the page doesn't). (2) A pattern that was used with `match` is anchored at the start of the line, and `findall` isn't. Checked: for the lines `GET /a 200`, `broken: GET /b 500`, `GET /c 404`, `p.match(line)` finds 2 and `p.findall(text)` 3. With `^...$` and no flag `findall` finds 0, with `re.MULTILINE` the right 2.
In techniques/strings/methods-before-regex/guide.toml, replace the Unless cell with:
> "You need to know the line of each match, or the pattern has `\s` or `[^...]`, which run on into the next line. `^` and `$` need `re.MULTILINE`, and a pattern that you used with `match` needs a `^` in front. If you make an object from every match anyway, the matching hardly counts"

**A4. Row "Parse dates with `strptime`" -> `fromisoformat`.** Changes the type of the result for the most common timestamp. `strptime("2026-12-30T12:00:00Z", "%Y-%m-%dT%H:%M:%SZ")` returns a naive datetime, `fromisoformat("2026-12-30T12:00:00Z")` an aware one. Comparing the two raises `TypeError: can't compare offset-naive and offset-aware datetimes`, `==` is silently False. Neither the page nor the note says it.
In techniques/io/timestamps/guide.toml, replace the Unless cell with (and add the same sentence to the note):
> "The width of the parts varies. With a `Z` or an offset the result has a time zone, where `strptime` with a literal `Z` gives one without"

**A5. Row "Join paths in a hot loop" -> "Strings, not `Path`", "72.0×".** 72× is only for an f-string with the folder worked out before the loop. Who uses `os.path.join`, the obvious "string" way, gets 8.99×.
In techniques/io/path-strings/guide.toml:
> Do this: "[An f-string with the folder made before the loop](README.md), or `os.path.join`"
> Gain: "72.0×, or 8.99× with `os.path.join`"
> Unless: "You open each file, or the parts come from users"

**A6. Row "Loop over a NumPy array" -> "`array.tolist()` first", "The array was 4.32× slower than a list".** That isn't the gain of the advice. 4.32× compares with a list that exists already. With `tolist()` the loop took 19.5 µs, against 46.3 µs over the array and 10.7 µs over the list.
In techniques/numbers/numpy/guide.toml, Gain cell:
> "A loop over 1,000 numbers took 46.3 µs over the array, 19.5 µs with `tolist()` first, and 10.7 µs over a list that was there already"

**A7. Row "Read many small Zstandard messages": "50 to 63× faster than `zstd.decompress` for each".** True only for messages compressed with a dictionary, which the row doesn't mention. Without one the table gives 15.14×, and the other run 12.21×.
In techniques/io/zstd-dictionaries/guide.toml, Gain cell:
> "With a dictionary 50 to 63× faster than `zstd.decompress` for each, without one 15.14×"
(If you prefer "12 to 15×", add to the note, after "which was 50 to 63× faster": "Without a dictionary it was 12 to 15×.")

**A8. Row "Nest quantifiers" -> possessive `++`.** No warning that a possessive quantifier changes what matches. Checked: `(\w+s)+` matches "cats", `(\w++s)++` doesn't. The note has this under "Don't use it when". The page also sends people to `google-re2` without its trap: its `\w` is ASCII only (`\w+` on "größe" gives "größe" with `re` and "gr" with `re2`).
In techniques/strings/regex-backtracking/guide.toml, Unless cell:
> "The rest of the pattern needs a character that the quantifier takes: `\w++s` never matches `cats`. Or you must search long texts from users: use the package `google-re2`, whose `\w` matches only ASCII"

**A9. Rule 3: "Passing them a generator expression gives most of that back."** Can be read as "you get most of the gain", which is the opposite of what is meant. It also understates: `sum(x for x in xs)` was 1.42× slower than the plain loop, `Counter(generator)` no faster than the loop.
Replace the sentence with:
> A generator expression in between takes the gain away again.

**A10. Rows that leave out a change in behavior.** An agent that can't open the notes learns nothing about these. All are in the notes, all checked here.
- "Compute the same result again" (`cache`): every caller gets the same object, so a list that one of them changes is changed for all. Unless cell in functions/cache/guide.toml, add at the end: " Callers that change the result change it for everybody."
- "Turn text into an enum member": an unknown text raises `KeyError`, not `ValueError`, so an `except ValueError` no longer catches it. Unless cell in objects/enums/guide.toml: "It runs a few times for each request. An unknown text raises `KeyError`, not `ValueError`"
- "Enter a `@contextmanager`", "4.79× if you enter one instance again and again": wrong results if the instance holds something for each use, such as a start time. Gain cell in functions/context-managers/guide.toml: "3.73×, and 4.79× if one instance that keeps nothing for each use is entered again and again"
- "Call `dataclasses.asdict`": `asdict` copies lists and dicts inside the record, the written-out dict shares them. Unless cell in objects/to-dict/guide.toml: "You convert a few. Lists and dicts inside the record are shared, not copied, unless you copy them"
- "Spend much of the time in `json`": both packages write compact `bytes`, and NaN becomes `null`. Unless cell in io/json-encoders/guide.toml: "Integers can have more than 64 bits: `orjson.loads` rounds them without an error. Both write compact `bytes`, not `str`, and `null` for NaN"
- "Call `json.loads` ... with options": the Unless cell is empty, but `JSONDecoder.decode` takes only `str` and raises `TypeError` for `bytes`. Unless cell for that row: "The input is `bytes`: a decoder takes only `str`"

And in "For agents:", after the sentence about "Don't use it when", add:
> If you can't open the notes, test the new code with empty and wrong input too, because the rows leave out most differences.

## B. Claims stronger than the results

**B1. Row "Run an `asyncio` server" -> uvloop "1.15× to 1.31× for an echo server, in CPU time".** The note says "In both [other runs], the echo servers were within noise". So two of three runs show no clear gain, and AGENTS.md says "within noise" means no claim. Gain cell in concurrency/uvloop/guide.toml:
> "1.15× to 1.31× for an echo server, in CPU time, but within noise in two of three runs"

**B2. Row "Go many times over objects of several classes, or over `int` and `float` mixed".** The page promises FT and JIT numbers "where they change the advice". They do here: with the JIT, grouping hardly helps (six classes 2.21×, grouped 1.98× slower than one), and on FT the conversion gained only 1.08 to 1.30×. Gain cell in interpreter/one-type-per-loop/guide.toml, add at the end:
> " With the JIT, grouping hardly helped, and on FT the gain from converting was small"

**B3. Row 46 of "Measure first" (`attach`, `dump`): "It must run 3.15 too".** Leaves out what stops most people: on Linux, attaching needs root, `CAP_SYS_PTRACE` or `ptrace_scope` 0 (docs of profiling.sampling, "Platform requirements", and the note). The row above names only macOS and Windows, which reads as if Linux needed nothing. Replace with:
> `python -m profiling.sampling attach -a PID`, or `dump -a PID`. It must run 3.15 too. On Linux this needs root or `CAP_SYS_PTRACE`, which `run` doesn't

**B4. "Compiled loops, also those from Numba, don't check indexes and integer sizes unless you do it".** Too general. Cython checks indexes by default, and so does mypyc. The note says it correctly (C, Numba, and Cython with `boundscheck=False`). Replace with:
> C, Numba, and Cython with `boundscheck=False` don't check indexes, and typed integers can wrap around: test them with empty and wrong input.

## C. Small things

- Row "Want to know what that would save", Unless: "As a permanent setting for code you didn't test" doesn't fit the column ("unless as a permanent setting"). Replace: "You would leave it on for code that you didn't test with it".
- Row "Pass a generator to `str.join` or `list`", Unless: "Memory matters for the consumer, as with `sum`" is hard to understand, and for the two consumers in the row the memory is the same (table: 5.7 MiB and 3.81 MiB either way). Replace: "The consumer takes one item at a time, as `sum` does. Then the generator saves memory".
- Row "Compress with gzip": the two ratios are against gzip at level 1. Python's default is 6 (and was 9), where the gain is larger: 3.21 ms against 587 µs. Replace the start of the Gain cell: "Against gzip at level 1, 2.14× to compress and 3.03× to decompress."
- Catalog, `json.loads(..., array_hook=tuple)`: "Parse straight into immutable values" holds only for arrays, objects stay dicts. Replace: "Parse arrays straight into tuples".

## Checked and right

All other rows of all tables agree with their notes: every number, also those without ×, and the JIT and FT remarks. The counts in "When the JIT helps" (8/7 jobs, 4/2, 1/4, 7 of 7, 7 of 8) follow from the two tables of jit-real-programs. Versions in the catalog, `gc` in 3.14.5, `gzip` and `tarfile` level 6, 7-8% for the JIT, PEP 836 withdrawn on 19 October 2026: right. `BrokenProcessPool` without `__main__`, `NotShareableError`, the lazy-imports filter, `gc.get_stats()` keys, `--flamegraph -o`: run and right. I found no two rows that contradict each other, apart from rule 7 against the note it rests on.

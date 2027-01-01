# Round two: findings

Machine: the shared 4-core VM (Xeon 2.1 GHz today), CPython 3.15.3. Variants took turns, and the timings behind a "confirmed" come from at least two separate runs, except the demonstration in 6, which ran once. All scripts are in this folder (`OUT`).

## Serious

### 1. GUIDE.md: "copy the dict for each thread" does nothing
- **Where:** GUIDE.md, "Let threads look up strings in one dict or set", column Unless: "The values are floats or strings made at run time: then copy the dict for each thread." GUIDE.md only. The note (`concurrency/sharing-objects`) says it correctly: "Let each thread make its own objects".
- **Problem:** `dict(d)`, `d.copy()` and even `copy.deepcopy(d)` keep the same float and string objects, so all threads still fight over the same reference counts. An agent with only this page will make a change that gains nothing.
- **Evidence:** `ft_dict_copy.py` on 3.15t, 2,000,000 lookups of float values, two runs, median time (CPU time of all threads):

| | Run 1 | Run 2 |
|---|---|---|
| 1 thread | 44.5 ms (45) | 49.6 ms (50) |
| 4 threads, one shared dict | 89 ms (150) | 92 ms (202) |
| 4 threads, `dict(SHARED)` in each | 99 ms (194) | 80 ms (194) |
| 4 threads, `copy.deepcopy(SHARED)` in each | 110 ms (198) | 90 ms (198) |
| 4 threads, `json.loads(TEXT)` in each | 37 ms (55) | 40 ms (73) |

- **Status:** confirmed.
- **Fix:** "The values are floats or strings made at run time: then let each thread build the dict itself, for example parse the file again. A copy, even `deepcopy`, still shares the values."

### 2. Two rows of the enum table show numbers under the wrong build
- **Where:** `objects/enums/README.md` lines 43 and 44 (`` `READ | WRITE, integers` `` and `` `Access.READ | Access.WRITE` ``). Cause: `table()` in `scripts/bench.py` doesn't escape `|`.
- **Problem:** in a Markdown table a pipe splits the cell even inside backticks. On GitHub the variant's name is cut in two, every time moves one column to the right, and the free-threaded time disappears. The reader sees 538 µs (default) under "default + JIT" and 540 µs (JIT) under "free-threaded". This is the headline result of the note (28.21×).
- **Evidence:** `pipe_demo.py` renders the file with GitHub's parser (cmark-gfm): `['combine two flags and test one', '`Access.READ', 'Access.WRITE`', '538 µs ±4%, 28.21× slower', '540 µs ±12%, 42.21× slower']` under the header `Case, Variant, default, default + JIT, free-threaded`. `pipes.py` checked every table in the repository: only these two rows are affected.
- **Status:** confirmed.
- **Fix:** in `table()`, join `cell.replace("|", "\\|")`. Write `\|` in the two rows, as GUIDE.md already does. A test that counts the cells of each table row would catch the next one (`pipes.py` does this).

### 3. Case study: "order" doesn't explain the difference between the agents
- **Where:** `case-studies/daily-report/README.md`: "What it lacked was an order of attack", "The difference may have come from the order", and the first row of "What changed in the guide" ("follows from the comparison"). GUIDE.md hints at it too: "The last one changed the structure early on."
- **Problem:** the speed of a finished program depends on which changes are in it, not on their order. The agent with the guide did reach the same structure (columns, arrays, `fork`, main process works too), and made 28 logged changes, 15 of them after it had moved to processes. So it didn't run out of time before the structure. What differs is in the final programs.
- **Evidence:** I took five ideas out of `without_guide.py` (`case/ablate.py`): blocks of 1 MB, skipping unpaid orders before parsing, `gc.freeze()` at exit, counting sessions in the workers, plain `Process` and `Pipe` in place of a pool. Medians with turns (minimum in brackets):

| | 11 rounds | 15 rounds | 11 rounds |
|---|---|---|---|
| without the guide | 0.317 s (0.290) | 0.354 s (0.293) | 0.359 s (0.311) |
| the same minus the five ideas | 0.404 s (0.389) | 0.416 s (0.385) | 0.425 s (0.354) |
| with the guide | 0.457 s (0.390) | 0.460 s (0.412) | 0.462 s (0.406) |

  So about 60% of the gap between the medians, and of the gap in CPU time (0.67, 0.80 and 0.89 s), comes from these five details. I didn't explain the rest. In a single process, blocks of 1 MB alone brought the guided agent's program from 0.85 to 0.75 s and from 0.86 to 0.72 s (`w_one_process.py` against `w_one_process_blocks.py`), so that part of the README's explanation holds.
- One fact in the same section doesn't match the logs:
  - "It came to columns in its ninth step, but for a quarter of the log at a time": at step 9 it was the whole log in one piece. Quarters came with the processes in step 13.
  - (Withdrawn: I first reported that "stop after about 20 minutes" is wrong. `prompt.txt` is an earlier draft, and the prompt that the agent really got had this limit.)
- **Status:** confirmed that the details explain most of the gap. That order played no part at all can't be shown with one run of each.
- **Fix:** "The final programs have the same structure and differ in details: blocks of 1 MB, skipping unpaid orders before parsing them, counting sessions in the workers, plain processes in place of a pool. Taking these out of the faster program closed about 60% of the gap. Why one agent found them and the other didn't, one run can't tell." Replace "What it lacked was an order of attack" with "We then added an order of work to the guide. Whether that helps wasn't tested." Consider adding the one detail that GUIDE.md lacks: in a short program, `Process` with a `Pipe` starts faster than a pool (379 to 332 ms in that agent's log).

### 4. Protocols with only methods are just as slow when the object doesn't match
- **Where:** `functions/type-checks`: "Methods ... belong to the class. Python then remembers the answer for each class ... a protocol with only methods 0.21 µs. That is still 6× to 7×". GUIDE.md repeats it: "6× to 7× if it has only methods or the class has `slots=True`".
- **Problem:** this holds only for objects that match. For the others, `__instancecheck__` in `Lib/typing.py` goes on after `_abc_instancecheck` and looks up each member with `getattr_static`, whatever the kind of protocol. Code that asks "is it this kind?" gets "no" often. The bench has "none match" only for the protocol with attributes.
- **Evidence:** `protocol_nomatch.py`, 1,000 objects that don't match, two runs: class check 26 and 28 µs, protocol with only methods **1,559 and 1,742 µs (60× and 62×)**, the same as the protocol with attributes (1,552 and 1,721 µs). `hasattr(x, "total")` took 25 and 28 µs. With `slots=True`, 2,047 and 2,013 µs.
- **Status:** confirmed.
- **Fix:** note: "Python remembers only a yes. An object that doesn't match is looked up member by member every time, about 60× as long as a check for the class, also with a protocol of only methods or a class with slots." GUIDE.md: "About 100× if the protocol has attributes, 6× to 7× if it has only methods and the object matches, 40× to 60× if it doesn't match". Add the case "protocol with only methods, none match" to bench.py.

### 5. The fast way to read small Zstandard messages is missing
- **Where:** `io/zstd-dictionaries`: "**Reading** took about 16 µs for each message, with or without a dictionary. `zstd.decompress` needs a new decompressor for every message, because a decompressor handles only one."
- **Problem:** it reads as if 16 µs were the price of reading. The `zstandard` package (0.26.0, has a wheel for 3.15) keeps one decompressor for all messages and reads the same frames with the same dictionary. Messages in a cache are often read more than written, so this matters more than the 20× for writing.
- **Evidence:** `zstd_read.py`, 2,000 messages from the note's generator, compressed by `compression.zstd`, results checked for equality. Two runs: `zstd.decompress(zstd_dict=d)` 34.3 and 28.6 ms, one `zstandard.ZstdDecompressor(dict_data=...)` **0.95 and 0.79 ms (36×)**. Without a dictionary 36.9 and 30.6 ms against 3.3 and 2.8 ms (11×). For writing the package gains nothing (1.78 against 1.67 ms).
- **Status:** confirmed on the default build. I didn't see a free-threaded wheel on PyPI.
- **Fix:** add both variants to "decompress" and write: "The standard library can't reuse a decompressor. If you read many small messages, the `zstandard` package can, and was N× faster." Mention it in the row of GUIDE.md.

### 6. `scripts/bench.py` can label a run with the GIL as "free-threaded"
- **Where:** `probe()` and `PROBE`. AGENTS.md: "`scripts/bench.py` checks that the JIT and the GIL are in the state each row claims."
- **Problem:** the probe starts a separate process that imports only pyperf and psutil. It never loads the benchmark. If bench.py or a variant imports an extension without free-threading support, the GIL comes back and the table still says "free-threaded".
- **Evidence:** `gil_demo/` imports a small C module that doesn't declare support. The unchanged script printed `free-threaded | 1 thread | 12.1 ms` and `4 threads | 11.9 ms, within noise` without a remark in the table, while the process reported `GIL enabled ... True`. It has happened in the repository: `compile-one-loop` says below its table that its free-threaded row "Cython, unchanged" ran with the GIL on.
- **Status:** confirmed. In the published tables I know of only that one row, which the note discloses.
- **Fix:** let the probe load bench.py, call each variant once as `PEAK_MEMORY` does, and then check `sys._is_gil_enabled()`. Mark such a row "GIL on" or exit. Until then, correct the sentence in AGENTS.md.

### 7. "Compile the one loop" doesn't say: look for a package first
- **Where:** `functions/compile-one-loop`, "after a better algorithm, the standard library and NumPy", and GUIDE.md, "First check that a better algorithm, the standard library and NumPy don't solve it".
- **Problem:** the main example is the edit distance, which nobody should compile by hand. Existing packages use a bit-parallel algorithm.
- **Evidence:** `distance.py` with the note's two words: tuned Python 1,214 and 1,228 µs, `rapidfuzz.distance.Levenshtein.distance` (4.0.1, wheels for both builds) 2.15 µs, **about 565× faster**. The note's best compiled loop is 56× faster than the same Python code.
- **Status:** confirmed.
- **Fix:** in both places: "First check that a better algorithm, the standard library, NumPy or an existing package doesn't solve it. For this very edit distance, rapidfuzz was N× faster than the plain Python, ten times more than our compiled loops." Add it as a variant.

### 8. Memory order: the stated main cause is wrong
- **Where:** `collections/memory-order`: "At this size, most of that is the work of making and freeing the objects" and "With more objects, a third thing matters: where they lie in memory."
- **Problem:** at 100,000 records, making and freeing is the smaller part. Grouping and adding up, which do the same work per record at any size, get five times slower per record. So memory matters most already at this size. The note's own table shows it: without the collector, a record costs 149 ns at 1,000 records and 580 ns at 100,000.
- **Evidence:** `memory_parts.py`, ns per record, collector off, two runs:

| | make | group | add up | free |
|---|---|---|---|---|
| 1,000 records | 55, 55 | 28, 28 | 26, 25 | 14, 14 |
| 100,000 records | 90, 93 | 135, 142 | 136, 159 | 42, 45 |

  With the collector on, making and freeing took 201 and 227 of 760 and 781 ns for the whole. The parts add up to less than the whole, which makes and groups each record in the same loop, so these shares are approximate.
- **Status:** confirmed. That the slowdown comes from cache misses is the likely reason, not something I measured.
- **Fix:** "Making and freeing the objects is about a quarter of that. Grouping them and going through the groups took five times as long per record as with 1,000 records, most likely because the objects no longer fit into the fast caches."

### 9. GUIDE.md leaves out side effects that the notes warn about
GUIDE.md tells agents to read the note before they change code. An agent that gets only this page can't, like the one in the case study. These rows lead such a reader to a change in behavior (`behavior.py`):

| Row | What is missing |
|---|---|
| "Turn a `bytearray` into `bytes`: `buffer.take_bytes()`" | It **empties the buffer**. In place of `bytes(buffer)`, later code finds `bytearray(b'')` |
| "`gc.disable()` while loading, then `gc.freeze()`" | No `gc.enable()`. The note has it in a `finally`. A server would run without the collector for good |
| "Compute the same result again: `functools.cache`" | It never forgets. The note calls that a memory leak with unlimited arguments |
| "Use `frozen=True` on records made in bulk: Leave it out" | The class can't be hashed any more: `TypeError` as a dict key or in a set |
| "Use a frozen dataclass as a dict key: a tuple or `NamedTuple`" | Keys of different types become equal: `{UserKey(1): "user"}.get(OrderKey(1))` returns `"user"`. With frozen dataclasses it returns `None`. The note `collections/key-types` doesn't say it either |
| Rule 1 and "Measure first": `python -m profiling.sampling run app.py` | Normally needs root on macOS and administrator rights on Windows ([documentation](https://docs.python.org/3.15/library/profiling.sampling.html#profiling-permissions)). Only the note says so, and only for Linux and macOS |

- **Status:** confirmed.
- **Fix:** add these to the "Unless" cells, for example "`take_bytes` empties the buffer", "`gc.disable()` while loading, then `gc.enable()` and `gc.freeze()`", "Use `lru_cache(maxsize=...)` if the arguments come from users". Add the point about equality to `key-types`.

## Less serious

### 10. One regular expression for several texts: the rule is too general
- **Where:** `io/search-large-file`: "They start differently: it took 1.91 s ... Now the `re` module has to try the alternatives at every byte." GUIDE.md: "One regular expression for all of them is faster only if they start the same".
- **Problem:** the ten "different" texts begin with `p`, `a`, `t`, `h`, `=`, `/`, `i` or `s`, which every line contains many times. `re` skips bytes that can't start any alternative (`_get_charset_prefix` in `Lib/re/_compiler.py`), so what counts is how common the first characters are.
- **Evidence:** `regex_starts.py`, one million lines, ten log words (`ERROR`, `WARNING`, `Traceback`, ...), two runs: one pattern with `mmap` 324 and 351 ms, `find` for each 356 and 385 ms, line loop 663 and 756 ms, line loop with one pattern 472 and 461 ms. With the note's texts, one pattern took 1,150 and 991 ms.
- **Status:** confirmed that one pattern is about 2× faster than the line loop here, and 1.4× to 1.6× inside it, where the note found it slower. Against `find` for each it is a tie.
- **Fix:** add this case. GUIDE.md: "One regular expression for all of them is faster if they start the same, about equal if they start with rare characters, and slower if they start with common ones."

### 11. `stdlib-since-3.14` contradicts the JIT notes
- **Where:** `interpreter/stdlib-since-3.14`: "Your program spends its time in your own Python code. The JIT is the bigger lever there."
- **Problem:** GUIDE.md, `choose-a-build` and `jit-real-programs` say to leave the JIT off: six of fifteen jobs got slower, five faster.
- **Status:** confirmed by reading.
- **Fix:** "Then look at your own code first. The JIT may help or hurt: measure it."

### 12. `statistics`: a faster deviation is in the standard library
- **Where:** `numbers/statistics`, "A comprehension with `math.fsum` was 6.06× faster."
- **Evidence:** `stats.py`, two runs, same result to all printed digits: `stdev` 464 and 383 µs, the note's version 85 and 70 µs, `math.dist(xs, [mean] * len(xs)) / math.sqrt(len(xs) - 1)` **21 and 17 µs (22×, and 4.1× faster than the note's)**. `math.sumprod(d, d)` over the differences took 41 and 33 µs. Also missing: `sum(xs) / len(xs)` was 2.0× faster than `fmean` (4.5 against 9.0 µs). Since 3.12, `sum` of floats corrects rounding errors too.
- **Status:** confirmed.
- **Fix:** use `math.dist` in the snippet and as a variant. `numbers/math-functions` recommends it already.

### 13. Numba is missing from the warning about unchecked indexes
- **Where:** `functions/compile-one-loop`: "C, and Cython with `boundscheck=False`, read whatever lies in memory ... and C integers wrap around".
- **Problem:** Numba does the same by default, and the note recommends it as the one with "the least work".
- **Evidence:** `numba_bounds.py`: `a[5]` of three items returned `7.365752e-317`, `2**62 + 2**62` gave `-9223372036854775808`, and the note's own `largest_drop` returned `0.0` for an empty array where Python raises `IndexError`.
- **Status:** confirmed.
- **Fix:** "C, Numba, and Cython with `boundscheck=False` ...", and mention `numba.njit(boundscheck=True)` for tests.

### 14. The snippet in `search-large-file` returns the wrong line for a missing text
- **Where:** `position = data.find(...)  # one text, -1 if it is missing`, and the next line uses `position` without a test.
- **Evidence:** `behavior.py`: for a text that isn't in the file, the snippet returns the last line of the file, without an error. `line_around` in bench.py tests for it.
- **Status:** confirmed.
- **Fix:** put `if position >= 0:` before the second line.

### 15. `Decimal` against cents: the best case for cents is missing
- **Where:** `numbers/decimal`: "The gain is in the arithmetic, where cents were 4.74× faster", for readers who "calculate with them again and again".
- **Evidence:** `cents.py`, two runs: `math.sumprod(CENTS, QUANTITIES)` 10.5 and 10.6 µs, the loop over cents 32.7 and 32.4 µs, `Decimal` 158 and 155 µs. So 15×, not 4.74×. When the prices are read from text, it hardly matters (2.6× in place of 2.35×), so the title of the note holds.
- **Status:** confirmed.
- **Fix:** add the variant to "multiply and add" and a sentence under "Use it when".

### 16. Smaller faults in `scripts/bench.py`
Shown with made-up results in `runner_edges.py`:
- `case_rows` takes its rows from the first build. With `--build ft --build gil`, every variant that needs a `GIL_ONLY` package disappears without a word, also from the column of the default build. Take the rows from all builds. If a benchmark had both `GIL_ONLY` and `MEASURE_MEMORY`, `zip(..., strict=True)` would stop with an error. None has both today.
- `format_time(0.9996)` gives `1e+03 ms`, and 1,010 KiB becomes `1.01e+03 KiB`. No published table has one.
- **Status:** confirmed. No published table is affected.

## Suspicion, to be measured

### 17. Strings whose hash is known already
- **Where:** `collections/key-types`: "other objects, as if they came from a file", and "text to member" in `objects/enums`.
- **Problem:** the same 1,000 strings are looked up in every round, so their hashes are computed before the timing. A string that was just read has none, and every variant has to compute it, which makes the ratios smaller.
- **Evidence:** `fresh_strings.py`, two runs, new strings for every round: the frozen dataclass was 3.95× and 3.89× slower than the tuple (4.78× and 4.85× with known hashes), nested dicts 1.18× and 1.21× faster (1.44× and 1.40×), `BY_VALUE[text]` 5.06× and 5.27× faster (6.85× and 6.91×).
- **Status:** the same in both runs, but the effect is below 1.5×. The advice doesn't change.
- **Fix:** say "their hashes are known already" in the notes, or make new strings for each round.

## No findings

`io/timestamps`, `bytes/text-encodings`, `io/sqlite-wal`, `interpreter/jit-slowdowns`, `interpreter/jit-real-programs`, `concurrency/uvloop`, `concurrency/start-workers`, `io/json-encoders`, `objects/to-dict`. For `concurrency/sharing-objects` the note itself has none, only its row in GUIDE.md (1). For these I checked the text against the tables, read the benchmarks, and looked up some statements about Python and SQLite in the sources. I didn't run their benchmarks again. The steps table of the case study wasn't measured again either.

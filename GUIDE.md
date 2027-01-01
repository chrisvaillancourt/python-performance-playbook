# Writing fast Python on 3.15

The whole playbook on one page, for people and for coding agents. Look up what your code does, see what to do instead and what it saves, then open the linked note for the measurements and the exceptions.

A good part of the old advice no longer holds. The interpreter specializes itself for the types it sees, a JIT and a build without the GIL are available, and parts of the standard library have been rewritten in C. So nothing here is taken over from older guides: every technique was measured on Python 3.15.3, and every API in the catalog was run, except for the debugger.

- [Rules in short](#rules-in-short)
- [Measure first](#measure-first)
- [Choose a build and a way to run in parallel](#choose-a-build-and-a-way-to-run-in-parallel)
- [What to do instead](#what-to-do-instead)
- [Advice to drop](#advice-to-drop)
- [APIs worth knowing](#apis-worth-knowing)
- [What an upgrade from 3.14 brings by itself](#what-an-upgrade-from-314-brings-by-itself)
- [Changes that can surprise you](#changes-that-can-surprise-you)
- [What isn't covered](#what-isnt-covered)

## How to read the numbers

- "1.5×" means 1.5 times faster than what a competent developer would otherwise write, on the default build, on one cloud VM (Intel Xeon at 2.3 GHz, Linux). Your ratio will differ, but large ones rarely turn around.
- "FT" marks a number from the free-threaded build, and "JIT" one with `PYTHON_JIT=1`. They are given where they change the advice.
- How the time grows with the size matters more than any ratio here. The 3.15 documentation has a [table of the cost of every operation on built-in types](https://docs.python.org/3.15/builtins/time-complexity.html).
- Every ratio in these tables also appears in the linked note, with its spread and the benchmark that produced it. A test checks this.
- Numbers from the release notes are labeled as theirs.

## Rules in short

1. **Measure before you change anything.** Run `python -m profiling.sampling run -a app.py`, and work on what it shows. Without `-a` you see only the main thread, and worker processes need `--subprocesses`.
2. **Do less work first.** A better algorithm or data structure, one query instead of a thousand, or a cache can win 10× and more. Rewriting a loop usually wins 1.1× to 2×. See [in which order to work](#in-which-order-to-work).
3. **Hand the whole collection to C.** `sum(xs)`, `"".join(xs)`, `Counter(xs)`, `sorted(xs)`, `a & b` and `pattern.findall(text)` run the loop for you. Passing them a generator expression gives most of that back. In a whole text, check that the pattern can't run on into the next line.
4. **In the Python loops that remain, avoid hidden calls:** properties, small helper functions, `**kwargs` wrappers and `@contextmanager`.
5. **Write plain code and let the interpreter specialize it.** Keep one type at each place. Don't hoist `append` or copy globals.
6. **Leave the JIT off unless you have measured your program with it.** `PYTHON_JIT=1` helps a few small hot loops, and slows down programs with much hot code. Let the test run for ten seconds or more.
7. **Use threads for CPU work only on the free-threaded build**, and give each thread its own data. Even reading shared floats, strings and handlers can make four threads slower than one. On the default build use processes or interpreters.
8. **Defer imports** that a command doesn't always need, with `lazy import`.
9. **Compile the last slow loop**, if one is left, it is small, and no package does the job. [Numba or Cython with types](#when-one-small-loop-is-still-too-slow) gave @@lowest: Cython, typed, prices@@ to @@highest: Numba against plain Python, tuned@@.
10. **Measure again, and keep the change only if it matters.** Within noise means no gain.

For agents: don't apply a tip outside a hot path that a profile or the user has pointed out. Read the "Don't use it when" section of the note before you change code. When you report a gain, report what you measured in the user's program, not a ratio from this page.

## Measure first

| Question | Command | Note |
|---|---|---|
| Where does the time go? | `python -m profiling.sampling run -a app.py`, and `--subprocesses` for a process pool. On macOS and Windows it needs administrator rights. Its table is printed after the program's own output. `--flamegraph -o profile.html` keeps them apart | [Sampling profiler](techniques/profiling/sampling-profiler/README.md) |
| What is a running process doing? | `python -m profiling.sampling attach -a PID`, or `dump -a PID`. It must run 3.15 too | [Sampling profiler](techniques/profiling/sampling-profiler/README.md) |
| How often is each function called? | `python -m profiling.tracing app.py` | [Sampling profiler](techniques/profiling/sampling-profiler/README.md) |
| Why does it start slowly? | `python -X importtime -c "import app"`, and read the second run. Check also that the [`.pyc` files](techniques/startup/interpreter-options/README.md) exist | [Slow imports](techniques/startup/find-slow-imports/README.md) |
| What uses the memory? | The package `memray`, or `tracemalloc.start()` and `take_snapshot()` | [tracemalloc](techniques/profiling/tracemalloc/README.md) |
| Does garbage collection matter? | `gc.get_stats()`, which has a `duration` since 3.15 | [Pausing GC](techniques/interpreter/pause-gc/README.md) |
| Which of two spellings is faster? | `python -m timeit -s "setup" "code"` | |
| Is a difference real? | [`pyperf`](https://pyperf.readthedocs.io/), or `scripts/bench.py` here | |
| Did the interpreter specialize this code? | `dis.dis(function, adaptive=True)` after some calls | [Hoisted methods](techniques/old-advice/hoisted-methods/README.md) |
| Which tasks are waiting for what? | `python -m asyncio pstree PID` | |

Five ways to fool yourself:

- Timing under a profiler or `tracemalloc`. Both change the speed, and not evenly.
- Timing two programs at the same time, or on a laptop that is getting hot.
- Trusting a difference below 5% from one run. With several threads or processes the times vary even more: let the versions take turns, and compare the CPU time too.
- Expecting the ratio from a table. A step that gets 8 times faster saves nothing if it took 1% of the time. [A case study](case-studies/daily-report/README.md) shows what the tips on this page did for a whole program.
- Testing with ten items when production has a million, or the other way around.

### In which order to work

The tables below are long, and most of their rows won't matter for your program. In [a case study](case-studies/daily-report/README.md), going through them one by one made a report 2.2 times faster. An agent with an earlier version of this guide got to 4.1 times, and one without it to 6 times, both with several processes. The last one changed the structure early on. That was one run of each, so this order is advice and not a measurement:

1. **Drop work.** Skip records you don't need before you parse them: test `b'"error"' in line`, parse only those lines, and check the field again afterwards. Compute things once. Don't parse or store fields that nobody reads.
2. **Change the shape of the data.** Don't make an object for each of 100,000 rows. Add up while you read, or work on whole columns: `times, users = zip(*rows)`. Read large files in blocks of about a megabyte.
3. **Split what is left over processes**, if it still takes longer than a few tenths of a second. Let each one read its own part and send back totals or arrays. Give the main process work too, and look at which process the others wait for.
4. **Then profile again, and look up the lines at the top** in the tables below.

## Choose a build and a way to run in parallel

| Your program | Run it with | What to expect |
|---|---|---|
| Waits for the network or disk | Default build, `asyncio` or threads | The interpreter's speed hardly matters |
| Runs Python in one thread for minutes | Default build. Try `PYTHON_JIT=1`, and keep it only if your own measurement shows a gain | In [fifteen jobs with real libraries](techniques/interpreter/jit-real-programs/README.md), the JIT made five faster, by 1.03× to 1.27×, and six slower, most of them by 1.10× to 1.26×. It wins on a few small loops and loses on [much hot code](techniques/interpreter/jit-slowdowns/README.md). See [the JIT, in more detail](#when-the-jit-helps) |
| Splits CPU work into parts that need the same large data, or data that can't be pickled | Free-threaded build (`3.15t`) with threads | @@free-threaded-scaling, calculate: default time of "1 thread" / FT time of "4 threads"@@ with 4 threads against one on the default build, when they [share nothing](techniques/concurrency/free-threaded-scaling/README.md). [Know what they can share](techniques/concurrency/sharing-objects/README.md). One thread takes [1.08 to 1.43 times as long](techniques/interpreter/choose-a-build/README.md) as on the default build |
| Splits CPU work into independent tasks | Default build, `ProcessPoolExecutor` or `InterpreterPoolExecutor` | @@worker-pools, default: 16 tasks, "ProcessPoolExecutor"@@ and @@worker-pools, default: 16 tasks, "InterpreterPoolExecutor"@@ with 4 workers and [tasks of 5 ms](techniques/concurrency/worker-pools/README.md), about as fast as threads on the free-threaded build. Group tasks under 0.25 ms. Return totals or arrays, not thousands of objects, and let the main process work meanwhile. Interpreters can't return an instance of a class from the main script |
| Calculates with large arrays | NumPy, on either build | See [NumPy](techniques/numbers/numpy/README.md) |
| Starts, does little and exits | Default build without the JIT | [Lazy imports](techniques/startup/lazy-imports/README.md) matter most |

Check at run time what you really have: `sys._is_gil_enabled()` after all imports, and `sys._jit.is_enabled()`.

### When the JIT helps

The JIT is still experimental in 3.15, and a [proposal](https://peps.python.org/pep-0836/) to turn it into a supported feature was withdrawn in October 2026. Small benchmarks make it look better than it is. Loops over numbers, attributes and method calls took [65–72% of the time](techniques/interpreter/choose-a-build/README.md) here, but one hot loop is its best case. The release notes give a mean gain of 7–8% over a benchmark suite on x86-64 Linux.

| Sign in your program | Expect | Measured |
|---|---|---|
| A few functions take 80% of the time | More likely a gain | Of the eight jobs with five such functions or fewer, four got faster and two slower |
| It takes ten functions or more to add up to 80% of the time | More likely a loss | Of the seven such jobs, one got faster and four slower |
| The [JIT's memory](techniques/interpreter/jit-slowdowns/README.md) grows to more than 3 MiB | A loss, often one that grows with time | All seven such jobs were slower after ten seconds. Seven of the eight others were faster |
| The hottest loop consists of `d[key]` | Often a loss | [1.23× slower to read, 1.29× to write](techniques/interpreter/jit-slowdowns/README.md). But a loop of `counts[word] = counts.get(word, 0) + 1` [got faster](techniques/interpreter/choose-a-build/README.md) |

Each sign had exceptions among fifteen real jobs, so none of them replaces a test. How to test it: run the real work with `PYTHON_JIT=0` and `PYTHON_JIT=1`, for ten seconds or more each. A short test often shows only part of the difference.

## What to do instead

### Collections and algorithms

<!-- table: Collections and algorithms -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Test `x in items` more than once | Build [a set](techniques/collections/membership/README.md) once | 4.00× at 10 items, 30.8× at 100 | You test one time only |
| Take items from the front of a list | [`deque.popleft()`](techniques/collections/queues/README.md) | 2.94× at 1,000 items, 68.4× at 10,000 | You need slices or access in the middle |
| Sort to get the first few | [`heapq.nlargest`](techniques/collections/top-k/README.md) or `nsmallest` | 8.44× for 10 of 10,000 | You want more than a tenth of them |
| Push negated numbers on a heap | [`heapq.heappush_max`](techniques/collections/top-k/README.md) (3.14) | 1.15× | |
| Scan a sorted list | [`bisect_left`](techniques/collections/sorted-lists/README.md) | 1,090× at 10,000 items | It isn't sorted |
| Sort after each `append` | [`insort`](techniques/collections/sorted-lists/README.md) | 30.6× | You can add everything first, then sort once |
| Sort with `cmp_to_key` | [A `key` function](techniques/collections/sort-keys/README.md), or a tuple of keys | `cmp_to_key` was 5.94× slower | The rule needs both items |
| Sort a mix of `int` and `float` | [Convert to one type first](techniques/collections/sort-keys/README.md) | The mix was 2.45× slower | |
| Group with `setdefault(key, [])` | [`defaultdict(list)`](techniques/collections/grouping/README.md) | 1.48× | Other code would add keys by looking them up |
| Count by hand | [`Counter(items)`](techniques/collections/grouping/README.md) | 1.54× | You add one at a time |
| Flatten a list of lists | [`[*xs for xs in lists]`](techniques/collections/flatten/README.md) (3.15) | 1.86× for short lists, 6.14× for long ones | You change the items on the way |
| Loop to compare two sets or dicts | [`a & b`, `isdisjoint`, `old.keys() - new.keys()`](techniques/collections/set-operations/README.md) | 2.20×, 2.81× and 1.50× | Order matters |
| Compare each item with the next one by index | [`itertools.pairwise`](techniques/collections/batches-and-pairs/README.md) | 1.28× | |
| Turn a generator into a list to cut it into chunks | [`itertools.batched`](techniques/collections/batches-and-pairs/README.md) | Memory. It is no faster than slicing a list | |
| Write `sum(x for x in xs)` | [`sum(xs)`](techniques/collections/aggregation/README.md) | 2.97× against a loop | |
| Use `any(... for ...)` where nothing matches | [A loop](techniques/collections/aggregation/README.md) | `any` was 1.50× slower | It isn't hot, or the match comes early |
| Pass a generator to `str.join` or `list` | [A list comprehension](techniques/collections/generators/README.md) | The generator was 1.14× and 1.31× slower | Memory matters for the consumer, as with `sum` |
| Catch `KeyError` for keys that are often missing | [`data.get(key, default)`](techniques/collections/missing-keys/README.md) | 1.88× at 50% missing, level at 10% | Nearly every key exists: then `try` wins |
| Use a frozen dataclass as a dict key in a hot loop | [A tuple or `NamedTuple`](techniques/collections/key-types/README.md) | The dataclass was 4.77× slower than a tuple, a `NamedTuple` 2.49× | The lookups aren't hot |
| Turn a dict into a cache key | [`frozendict(d)`](techniques/collections/frozendict/README.md) (3.15) | 2.06×, and 18.6× if you keep it | Values can't be hashed |
| Make an object for each of 100,000 rows, only to add them up | [Add up while you read](techniques/collections/memory-order/README.md) | 7× to 9.6× without parsing, 1.15× for a whole program. Visiting a million objects in random order took 6.91× as long as in the order they were made | Later steps need the records |
| Keep millions of numbers in a list | [`array("d")`](techniques/collections/compact-numbers/README.md) | 798 KiB instead of 3.05 MiB | You loop over them in Python |

<!-- end -->

### Functions and objects

<!-- table: Functions and objects -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Compute the same result again | [`functools.cache`](techniques/functions/cache/README.md) or `lru_cache` | 4.94× for a ten-step loop | The call takes under 100 ns, or arguments rarely repeat |
| Call a tiny function millions of times | [Write it out, or pass a batch](techniques/functions/calls/README.md) | 1.53× | The function does real work |
| Test one value against dozens of constants | [A dict of handlers](techniques/functions/dispatch/README.md) | 1.36× for the last of six names, and more with every branch | There are few branches, or the JIT is on |
| Test `isinstance(x, P)` with a `runtime_checkable` protocol | [Test the class, or call a method that all classes have](techniques/functions/type-checks/README.md) | About 100× if the protocol has attributes, 6× to 7× if it has only methods or the class has `slots=True` | You must accept classes you don't know |
| Use `functools.singledispatch` in a hot loop | [A method on each class](techniques/functions/type-checks/README.md) | 6.91×, and 3.67× with `if isinstance(...)` | You can't change the classes |
| Enter a `@contextmanager` in a hot loop | [A class with `__enter__` and `__exit__`](techniques/functions/context-managers/README.md) | 3.70× | The body does I/O |
| Read a `@property` in a hot loop | [A plain attribute](techniques/objects/attribute-access/README.md) or `cached_property` | A property took 1.79× as long, 2.25× with the JIT | It computes something |
| Turn text into an enum member with `Status(text)` | [A dict from value to member](techniques/objects/enums/README.md) | 5.66× | It runs a few times for each request |
| Combine enum flags with `\|` in a hot loop | [Combine them once](techniques/objects/enums/README.md), and test with `in` | Combining and testing took 28.21× as long as with integers, `in` alone 4.45× | You test for any of several flags: that is `&`, while `in` means all |
| Call `dataclasses.asdict` for many records | [Write out the dict](techniques/objects/to-dict/README.md) | 9×, and 6× with nested records | You convert a few |
| Create many small records | [`@dataclass(slots=True)`](techniques/objects/construction/README.md) | 55.6 KiB instead of 94.7 KiB for 1,000 | You add attributes later |
| Use `frozen=True` on records made in bulk | [Leave it out, or use a tuple](techniques/objects/construction/README.md) | Frozen was 2.33× slower to create | You create few |
| Call `copy.deepcopy` | [Copy the known shape by hand](techniques/objects/copying/README.md) | 10.15×; pickle 3.19× | Objects are shared inside the data |

<!-- end -->

### Text and bytes

<!-- table: Text and bytes -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Join a few strings with `+` | [An f-string](techniques/strings/formatting/README.md) | 1.98×. With numbers it is level with `%`, and `{n:d}` is slower than `{n}` | It is a log message or SQL |
| Build a string with `+=` in a loop | [Collect in a list, then `"".join(parts)`](techniques/strings/build/README.md) | 2.12×, or 10.2× if the pieces are in a list already | There are only a few pieces: use an f-string |
| Grow a string on an object, `self.text += piece` | [Keep a list of parts there](techniques/strings/build/README.md) | `+=` on an attribute was 36.5× slower than on a local name at 10,000 pieces, and gets worse with length | |
| Search for fixed text with `re` | [`in`, `startswith`, `partition`](techniques/strings/methods-before-regex/README.md) | 2.34×, 4.17× and 1.32× | The format varies |
| Run a pattern on each line | [`pattern.findall(text)`](techniques/strings/methods-before-regex/README.md) | 1.66× | You make an object from every match anyway. Then the matching hardly counts |
| Delete characters, or replace rare ones | [`text.translate(table)`](techniques/strings/replace-characters/README.md) | Five `.replace()` calls were 2.55× slower | Most texts need escaping: then chained `.replace()` was 3.73× faster |
| Nest quantifiers, as in `(\w+\s?)+` | [Possessive `++` or a simpler pattern](techniques/strings/regex-backtracking/README.md) | Exponential time becomes linear | |
| Slice large `bytes` | [`memoryview`](techniques/bytes/memoryview-slices/README.md) | 1.60× at 4 KiB, 16.4× at 64 KiB | Pieces are tiny |
| Turn a `bytearray` into `bytes` | [`buffer.take_bytes()`](techniques/bytes/take-bytes/README.md) (3.15) | 9.41×, and 1.70× on an M3 Max | You can join chunks instead, which was faster still |
| Decode fixed-size records | [`Struct.iter_unpack`](techniques/bytes/binary-records/README.md) | 4.87× | |
| Encode or decode many megabytes as base64 | [`pybase64`](techniques/bytes/text-encodings/README.md), a package | 12.5× and 13.9× for 64 KiB | The data is small |

<!-- end -->

### Numbers

<!-- table: Numbers -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Calculate with a hundred numbers or more | [NumPy](techniques/numbers/numpy/README.md) | 2.70× at 100, 76.8× at 100,000 | You convert back and forth, or loop over the array |
| Loop over a NumPy array | [`array.tolist()` first](techniques/numbers/numpy/README.md) | The array was 4.40× slower than a list | You can vectorize |
| Call `statistics.mean` | [`statistics.fmean`](techniques/numbers/statistics/README.md) | 34.91× | The result must be exact, or the numbers are `Fraction` |
| Write a dot product | [`math.sumprod`](techniques/numbers/math-functions/README.md) (3.12) | 2.84× | |
| Count bits, take a power with a modulus | [`x.bit_count()`, `pow(a, b, m)`](techniques/numbers/math-functions/README.md) | 4.46× and 461× | |

<!-- end -->

### Files and data formats

<!-- table: Files and data formats -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Write many short lines | [Join them and write once](techniques/io/write-lines/README.md) | 2.24× | Someone watches the output |
| Read lines to filter them | [Open in binary mode](techniques/io/read-lines/README.md) | 1.57× | You need `str` for every line |
| Search a large file line by line for a fixed text | [Search the bytes](techniques/io/search-large-file/README.md) with `mmap` and `find`, or in pieces of 1 MiB | 2.4× to 3.5×, and at least 2.07× for ten texts. One regular expression for all of them is faster only if they start the same | You need to look at every line. Don't use `mmap` if the file can get truncated |
| Call `json.loads` or `json.dumps` with options in a loop | [One `JSONDecoder` or `JSONEncoder`](techniques/io/json-dump/README.md) | 1.90× and 1.58×. Each call with an option creates a new one | |
| Call `json.dump(data, file)` | [`file.write(json.dumps(data))`](techniques/io/json-dump/README.md) | 5.46× | The text doesn't fit in memory |
| Spend much of the time in `json` | [orjson or msgspec](techniques/io/json-encoders/README.md) | Writing 6.13× and 4.07×, reading 2.15× and 2.24×, or 2.58× into typed objects | Integers can have more than 64 bits: `orjson.loads` rounds them without an error |
| Compress with gzip | [`compression.zstd`](techniques/io/zstandard/README.md) (3.14) | 2.14× to compress, 3.04× to decompress, and smaller | The reader needs gzip |
| Compress many small, similar messages | [One `ZstdCompressor` with a trained dictionary](techniques/io/zstd-dictionaries/README.md) | 42% of the size, where zstd alone kept 99%. 20.22× faster than `zstd.compress` for each | You can put many messages into one frame, which was smaller and faster still |
| List a folder and test each path | [`os.scandir`](techniques/io/directories/README.md) | 6.32× | The folder is small |
| Use `Path.rglob` on a large tree | [`os.walk` or `Path.walk`](techniques/io/directories/README.md) | 3.75× and 3.52× | |
| Join paths in a hot loop | [Strings, not `Path`](techniques/io/path-strings/README.md) | 72.0× | You open each file |
| Commit each inserted row | [`executemany` in one transaction](techniques/io/sqlite-inserts/README.md) | 147× | Each row must survive a crash |
| Need many small SQLite commits | [`PRAGMA journal_mode=WAL`](techniques/io/sqlite-wal/README.md) | 8× with one row in each. With `synchronous=NORMAL` 60×, but a power failure can undo the last commits | The file is on a network drive |
| Read CSV with `DictReader` | [`csv.reader` and a column index](techniques/io/csv-rows/README.md) | 2.58× | Rows vary in length |
| Parse ISO dates with `strptime` | [`datetime.fromisoformat`](techniques/io/timestamps/README.md) | 40× | The format isn't ISO 8601 |
| Format the time of every record to group them | [Count by date and hour](techniques/io/timestamps/README.md), and format each group once | 10.66×, and 16.76× by slicing ISO text | |
| Log with an f-string | [`logger.debug("saved %s", x)`](techniques/io/disabled-logging/README.md) | 10.9× when the level is off | |
| Pickle large buffers | [`buffer_callback=`](techniques/io/pickle-buffers/README.md) | No copies at all | `multiprocessing` does the pickling |

<!-- end -->

### Threads, processes and asyncio

<!-- table: Threads, processes and asyncio -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Share a counter, list or object between threads | [Local results, combined at the end](techniques/concurrency/shared-state/README.md) | FT: a lock for each step took 2.73× as long as one thread | The default build |
| Read a float, string or large integer that was made at run time from a shared list, dict, object or global | [Copy it to a local variable before the loop](techniques/concurrency/sharing-objects/README.md), or give each thread its own | FT: four threads were 5.20× slower than one, and 1.90× faster with a local copy | It is a constant in the source code, or an integer up to 1,024 |
| Let threads look up strings in one dict or set | [Intern its keys with `sys.intern`](techniques/concurrency/sharing-objects/README.md), or use a local `frozenset` | FT: 3.52× slower than one thread, and 2.50× faster with interned keys | The values are floats or strings made at run time: then copy the dict for each thread. Interned strings are never freed on FT |
| Keep handlers in a shared dict | [`if name == ...`, or a tuple of functions](techniques/concurrency/sharing-objects/README.md) | FT: 3.20× slower than one thread with a dict, 3.42× faster with the tuple | There are many names: then number them and use the tuple, which works only for functions at the top level of a module |
| Send tiny tasks to a process pool | [`map(..., chunksize=n)`](techniques/concurrency/worker-pools/README.md) | At 20 µs a task the pool was 6.11× slower than a loop without it, and 2.58× faster with it | Threads and interpreters ignore `chunksize`: use `batched` |
| Start a pool in a short program | [Make imports lazy that the tasks don't use](techniques/concurrency/start-workers/README.md), and reuse the pool | Starting four workers took 102 ms, 71.1 ms with lazy imports, and 13.9 ms with `fork` | The pool lives for minutes. Don't `fork` a program that has threads |
| Send large data to a worker | [`SharedMemory`, or a `memoryview` to an interpreter](techniques/concurrency/large-arguments/README.md) | 2.19× and 203× for 16 MiB | The worker can read it itself |
| Start tasks that often finish at once | [The eager task factory](techniques/concurrency/eager-tasks/README.md) (3.12), or `eager_start=True` for one task (3.14) | 1.91× with the factory. A plain `await` without a task was 19.9× | Every task waits |
| Run an `asyncio` server with many small messages | [uvloop](techniques/concurrency/uvloop/README.md) | 1.25× and 1.29× for an echo server, in CPU time | Handlers do more than a few microseconds of work. The saving is about 1.4 µs for each message |
| Pass many items through `queue.Queue` | [`queue.SimpleQueue`](techniques/concurrency/simple-queue/README.md) | 8.23× | You need `maxsize` or `join()` |
| Let threads share one generator | [`threading.serialize_iterator`](techniques/concurrency/shared-iterators/README.md) (3.15) with batches | 2.41×, FT 4.65× | You can split a list |
| Leave out a subprocess timeout for speed | [`run(..., timeout=60)`](techniques/concurrency/subprocess-wait/README.md) | No delay any more since 3.15 | |

<!-- end -->

### Startup and memory

<!-- table: Startup and memory -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Import modules that many runs don't use | [`lazy import`](techniques/startup/lazy-imports/README.md) (3.15) | 6.90× faster start in one example | Importing has effects you rely on |
| Want to know what that would save | [`-X lazy_imports=all`](techniques/startup/lazy-imports-everywhere/README.md) | 1.17× for `python -m asyncio --help` | As a permanent setting for code you didn't test |
| Build a large structure that stays | [`gc.disable()` while loading, then `gc.freeze()`](techniques/interpreter/pause-gc/README.md) | 1.81×, FT 3.08× | The code creates cycles |
| Mix classes, or `int` and `float`, in one loop | [One type for each loop](techniques/interpreter/one-type-per-loop/README.md) | Six classes were 1.47× slower than one, mixed numbers 1.60× slower than integers | The loop body does real work |

<!-- end -->

### When one small loop is still too slow

First look for a package that does it, a better algorithm, or a function of the standard library or NumPy. Then rewrite the loop in [plain Python without hidden calls](techniques/functions/compile-one-loop/README.md), which gained @@ratio: plain Python, tuned@@ for an edit distance. Then compile that loop, with C types. The [note](techniques/functions/compile-one-loop/README.md) compares the tools.

<!-- table: When one small loop is still too slow -->

| Your loop | Compile it with | Gain | Unless |
|---|---|---|---|
| Works on numbers in arrays | [Numba](techniques/functions/compile-one-loop/README.md) | 25.74×, where NumPy gave 3.65× | You need the free-threaded build, or NumPy 2.6 |
| Works on text, or goes into a package | [Cython with C types](techniques/functions/compile-one-loop/README.md) | 44× for text, 12.15× for numbers | Users must build it and have no compiler |
| Exists in C already | [cffi](techniques/functions/compile-one-loop/README.md) | 53× for text, 11.94× for numbers, like ctypes | |
| Is typed Python that you don't want to change | [mypyc](techniques/functions/compile-one-loop/README.md) | 6.55× for numbers, but only 1.07× for text | |
| Is a tiny function that Python calls in a loop | [Compile the loop around it](techniques/functions/compile-one-loop/README.md) | The call alone made it 2.88× slower with cffi, 13.46× with ctypes | |

<!-- end -->

The gains for text are against the better Python version. Compiled loops, also those from Numba, don't check indexes and integer sizes unless you do it: test them with empty and wrong input.

On the free-threaded build, check `sys._is_gil_enabled()` after the import. Cython modules turn the GIL back on unless they are compiled with `freethreading_compatible=True`.

## Advice to drop

These tips are common, and were wrong or not worth it when measured on 3.15.

<!-- table: Advice to drop -->

| Old advice | Measured on 3.15 |
|---|---|
| Hoist methods: `append = out.append` | [Slower](techniques/old-advice/hoisted-methods/README.md) for `append`: 1.23×, and 1.37× with the JIT |
| Copy globals and built-ins into locals | [No difference](techniques/old-advice/local-copies/README.md) worth having. The exception is a [number or string made at run time](techniques/concurrency/sharing-objects/README.md) that several threads read on FT |
| `+=` on a string copies it every time | [Not for a local variable](techniques/strings/build/README.md). `join` is still faster, and an attribute is still a trap |
| A comprehension is much faster than `append` | [1.29×](techniques/old-advice/append-loops/README.md) for a multiplication, 1.10× with a call. Still worth it on FT: 1.73× |
| `map(lambda ...)` beats a comprehension | [The slowest choice](techniques/old-advice/append-loops/README.md) on every build |
| `enumerate` is faster than indexing | [1.11× slower](techniques/old-advice/small-idioms/README.md), but still clearer |
| `__slots__` makes attribute access faster | [Within noise](techniques/objects/attribute-access/README.md) for reading. It saves memory |
| `match`, or a dict of handlers, is faster than `if`/`elif` | [`match` never was](techniques/functions/dispatch/README.md). A dict won by 1.08× for an even mix of six names, lost when the first one matched, and lost everywhere with the JIT |
| A list beats a set for a handful of items | [The set won](techniques/collections/membership/README.md) even with two |
| `try` is always cheaper than testing first | [Only when failures are rare](techniques/collections/missing-keys/README.md) |
| Use generators for speed | [They save memory](techniques/collections/generators/README.md), not time |
| Always use `translate` for escaping | [Chained `.replace()` won](techniques/strings/replace-characters/README.md) where many characters needed it |
| uvloop makes `asyncio` 2 to 4 times faster | [1.25× to 1.58×](techniques/concurrency/uvloop/README.md) here, and hardly noticeable once the handlers do some work |
| Use `mmap` to read lines faster | [A plain loop over the file](techniques/io/read-lines/README.md) in binary mode was faster |
| `PRAGMA synchronous=OFF` is the way to fast SQLite writes | [A write-ahead log with `NORMAL`](techniques/io/sqlite-wal/README.md) was faster than `OFF` alone for small commits, and can't corrupt the file in a power failure. `OFF` on top of it saves little time |
| `Decimal` is too slow, so count money in integer cents | [Rarely worth it](techniques/numbers/decimal/README.md): cents were 2.20× faster to read and add up, which saves 0.13 s for a million prices, and 2.04× slower to write |
| Run with `-O` or `-OO` | [Removes asserts and `if __debug__:` blocks](techniques/startup/interpreter-options/README.md), and with `-OO` docstrings. Nothing gets faster by itself |
| `fromisoformat` can't parse real timestamps | [It can since 3.11](techniques/io/timestamps/README.md) |
| Base 32 and base 85 are too slow in the standard library | [Not any more](techniques/bytes/text-encodings/README.md). They are written in C since 3.15. For base 64, a package is still much faster |
| Threads never help CPU-bound Python | [They do on the free-threaded build](techniques/concurrency/free-threaded-scaling/README.md) |
| The JIT doesn't help integer loops | [It does](techniques/interpreter/choose-a-build/README.md): 38 µs against 53.2 µs |
| Turn the JIT on for any long-running program | [Six of fifteen jobs](techniques/interpreter/jit-real-programs/README.md) with real libraries got slower, most of them by 1.10× to 1.26× |

<!-- end -->

## APIs worth knowing

A catalog of what newer versions added for speed, memory or finding problems. In the last column, a link leads to a measurement. "Works" means that [tests/test_guide_apis.py](tests/test_guide_apis.py) uses the API and checks its result, on both builds. It makes no claim about speed.

### Language and interpreter

| API | Since | What it is for | Evidence |
|---|---|---|---|
| `lazy import x`, `lazy from x import y`, `__lazy_modules__` | 3.15 | Load a module at its first use | [Measured](techniques/startup/lazy-imports/README.md) |
| `sys.set_lazy_imports`, `-X lazy_imports` | 3.15 | Make existing imports lazy without editing them. A filter set with `set_lazy_imports_filter` can only make imports eager, also those that say `lazy` | [Measured](techniques/startup/lazy-imports-everywhere/README.md) |
| `[*xs for xs in lists]`, `{**d for d in dicts}` | 3.15 | Unpack in a comprehension | [Measured](techniques/collections/flatten/README.md) |
| `frozendict` | 3.15 | An immutable, hashable dict | [Measured](techniques/collections/frozendict/README.md) |
| `sentinel("MISSING")` | 3.15 | A default that can't be mistaken for a value | Works |
| `PYTHON_JIT=1`, `sys._jit` | 3.13, 3.14 | Turn the JIT on and check it | [Measured](techniques/interpreter/jit-real-programs/README.md) |
| Free-threaded build, `sys._is_gil_enabled()` | 3.13, supported since 3.14 | Threads that run Python in parallel | [Measured](techniques/concurrency/free-threaded-scaling/README.md) |
| Annotations evaluated on demand | 3.14 | Type hints aren't evaluated at import, and need no quotes | Works |
| `t"..."` template strings | 3.14 | Pass text and values to a library separately | Works |
| `def f[T](x: T)`, `type X = ...` | 3.12 | Generics that are evaluated only on demand | Works |

### Finding problems

| API | Since | What it is for | Evidence |
|---|---|---|---|
| `profiling.sampling` | 3.15 | Profile a program or a live process from outside | [Measured](techniques/profiling/sampling-profiler/README.md) |
| `profiling.tracing` | 3.15 | The new name of `cProfile` | [Measured](techniques/profiling/sampling-profiler/README.md) |
| `gc.get_stats()` with `duration` and `candidates` | 3.15 | See what collections cost | Works |
| `python -m timeit --target-time` | 3.15 | Choose how long each timing runs | Works |
| `python -X importtime=2` | 3.14 | Also list imports that were already loaded | Works |
| `python -m asyncio ps PID`, `pstree PID` | 3.14 | Show the tasks of a live process and what they await | Works |
| `sys.remote_exec(pid, script)`, `python -m pdb -p PID` | 3.14 | Run code in a live process, or debug it | Works (`remote_exec`) |
| `sys.monitoring` | 3.12 | Watch chosen functions only, for your own tools | Works |
| `python -X perf` | 3.12 | Show Python functions in Linux `perf` | Works (the map file) |
| `dis.dis(f, adaptive=True)` | 3.11 | See specialized instructions | Works |

### Data and algorithms

| API | Since | What it is for | Evidence |
|---|---|---|---|
| `heapq.heappush_max`, `heappop_max`, `heapify_max` | 3.14 | A heap with the largest item on top | [Measured](techniques/collections/top-k/README.md) |
| `functools.Placeholder` | 3.14 | `partial` with a gap in the positional arguments | [Measured](techniques/functions/calls/README.md) |
| `itertools.batched` | 3.12, `strict=` 3.13 | Chunks of any iterable | [Measured](techniques/collections/batches-and-pairs/README.md) |
| `itertools.pairwise` | 3.10 | Overlapping pairs | [Measured](techniques/collections/batches-and-pairs/README.md) |
| `bisect` functions with `key=` | 3.10 | Search sorted records by one field | Works |
| `copy.replace(record, field=...)` | 3.13 | Change one field of an immutable record | Works |
| `math.sumprod` | 3.12 | Dot product | [Measured](techniques/numbers/math-functions/README.md) |
| `math.fma` | 3.13 | Multiply and add with one rounding | Works |
| `math.integer` | 3.15 | `gcd`, `comb`, `isqrt` and others, for integers | Works |
| `array` codes `"e"`, `"Zf"`, `"Zd"` | 3.15 | Half-precision and complex numbers | Works |
| `json.loads(..., array_hook=tuple)` | 3.15 | Parse straight into immutable values | Works |

### Concurrency

| API | Since | What it is for | Evidence |
|---|---|---|---|
| `InterpreterPoolExecutor`, `concurrent.interpreters` | 3.14 | Parallel Python in one process, on any build | [Measured](techniques/concurrency/worker-pools/README.md) |
| `threading.serialize_iterator`, `synchronized_iterator`, `concurrent_tee` | 3.15 | Share iterators between threads | [Measured](techniques/concurrency/shared-iterators/README.md) |
| `executor.map(..., buffersize=n)` | 3.14 | Don't read all input before the first result | Works |
| `ProcessPoolExecutor.terminate_workers()`, `kill_workers()` | 3.14 | Stop work that hangs | Works |
| `os.process_cpu_count()` | 3.13 | The number of CPUs this process may run on. It doesn't see the CPU quota of a container: set `PYTHON_CPU_COUNT` there | Works |
| `Queue.shutdown()` | 3.13 | End all consumers without a special item | Works |
| `SharedMemory(..., track=False)` | 3.13 | Attach without taking over the cleanup | [Measured](techniques/concurrency/large-arguments/README.md) |
| `asyncio.TaskGroup`, `asyncio.timeout` | 3.11 | Run tasks together, with a deadline | Works |
| `TaskGroup.cancel()` | 3.15 | Stop the rest once you have an answer | Works |
| `eager_task_factory`, `create_task(..., eager_start=True)` | 3.12, 3.14 | Skip the event loop for tasks that don't wait | [Measured](techniques/concurrency/eager-tasks/README.md) |

### Files and buffers

| API | Since | What it is for | Evidence |
|---|---|---|---|
| `compression.zstd` | 3.14 | Faster than gzip at about the same size. It has a checksum only if you ask for one | [Measured](techniques/io/zstandard/README.md) |
| `zstd.train_dict()`, `ZstdDict.as_digested_dict` | 3.14 | Compress small messages | [Measured](techniques/io/zstd-dictionaries/README.md) |
| `bytearray.take_bytes()` | 3.15 | Get `bytes` without a copy, and empty the buffer | [Measured](techniques/bytes/take-bytes/README.md) |
| `bytearray.resize()` | 3.14 | Grow or shrink a buffer in place | Works |
| `os.readinto(fd, buffer)` | 3.14 | Read into memory you already have | Works |
| `hashlib.file_digest(file, "sha256")` | 3.11 | Hash a file without a loop | Works |
| `Path.copy()`, `Path.move()`, `Path.info` | 3.14 | Copy trees, and keep the file type from a listing | Works |
| `Path.walk()` | 3.12 | Walk a tree with `Path` objects | [Measured](techniques/io/directories/README.md) |
| `os.statx()` | 3.15 | Ask Linux only for the fields you need | Works |
| `sqlite3.connect(..., autocommit=False)` | 3.12 | Transactions that behave as in other databases. Set PRAGMAs before you turn it on | Works |

## What an upgrade from 3.14 brings by itself

These calls got faster without any change to your code. The first column is what to look for in a profile.

| Call | 3.15 against 3.14 |
|---|---|
| `base64` with base 32 and base 85 | [More than 100× and 40×](techniques/bytes/text-encodings/README.md) for 64 KiB |
| `bytes.hex`, `binascii.hexlify` | [5.93×](techniques/interpreter/stdlib-since-3.14/README.md) for 64 KiB, nothing for a short digest |
| `date.today()` | [4.62×](techniques/interpreter/stdlib-since-3.14/README.md) |
| `csv.Sniffer().sniff()` | [3.70×](techniques/interpreter/stdlib-since-3.14/README.md) |
| `base64.b64encode`, `b64decode` | [2.63× and 1.94×](techniques/bytes/text-encodings/README.md) |
| `json.dumps` of ASCII strings without quotes or line breaks | [@@stdlib-since-3.14: json.dumps(list of strings)@@](techniques/interpreter/stdlib-since-3.14/README.md), and @@ratio or "nothing": json.dumps(strings with a quote)@@ with a quote in each |
| `Popen.wait(timeout=...)` | [No more delay](techniques/concurrency/subprocess-wait/README.md) after the process ends |
| Plain Python code | [Little change](techniques/interpreter/choose-a-build/README.md) without the JIT |

## Changes that can surprise you

- Processes start with `forkserver` on Linux since 3.14. A script that starts a pool without `if __name__ == "__main__":` [now fails](techniques/concurrency/worker-pools/README.md) with `BrokenProcessPool`. Workers also don't inherit what the parent had loaded. Pass it, or load it with `initializer=`. The [first start](techniques/concurrency/start-workers/README.md) is several times slower than with `fork`.
- UTF-8 is the default text encoding on every platform since 3.15.
- `gzip` and `tarfile` compress at level 6 by default since 3.15, not 9. That is faster, and the files are slightly larger.
- Garbage collection went back from incremental to generational in 3.14.5 and 3.15. Settings tuned for 3.14.0 may not fit.
- The name `cProfile` still works. The documentation now calls it `profiling.tracing`.
- An extension module that doesn't support free threading turns the GIL back on when it is imported.

## What isn't covered

- More than four threads. The machine has four virtual CPUs.
- Extensions in Rust with PyO3, C++ with nanobind, or by hand against the C API.
- Dataframes, such as `polars` or `pandas`.
- Building CPython yourself with other options.
- Windows. Nothing here was run on it.

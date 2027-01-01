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

- "1.5×" means 1.5 times faster than what a competent developer would otherwise write, on the default build, on cloud VMs (Intel Xeon at 2.1 or 2.3 GHz, Linux). Your ratio will differ, but large ones rarely turn around.
- Of 914 ratios that were [measured twice](records/2027-01-review-of-round-one/repeats.md), on different machines of the same kind, 68% agreed within 10% and 92% within 25%. So 1.1× is a maybe, and 2× is real. Gains from four threads or processes moved the most, between 2× and 3.4×, because the four virtual CPUs are shared with others.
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
9. **Compile the last slow loop**, if one is left, it is small, and no package does the job. [Numba or Cython with types](#when-one-small-loop-is-still-too-slow) gave 12 to 50×.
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

The tables below are long, and most of their rows won't matter for your program. In [a case study](case-studies/daily-report/README.md), going through them one by one made a report 2.2 times faster. Versions with another structure and several processes got to between 4 and 6 times. So try these first. The order is advice and not a measurement:

1. **Drop work.** Skip records you don't need before you parse them: test `b'"error"' in line`, parse only those lines, and check the field again afterwards. Compute things once. Don't parse or store fields that nobody reads.
2. **Change the shape of the data.** Don't make an object for each of 100,000 rows. Add up while you read, or work on whole columns: `times, users = zip(*rows)`. Read large files in blocks of about a megabyte.
3. **Split what is left over processes**, if it still takes longer than a few tenths of a second. Let each one read its own part and send back totals or arrays. Give the main process work too, and look at which process the others wait for.
4. **Then profile again, and look up the lines at the top** in the tables below.

## Choose a build and a way to run in parallel

| Your program | Run it with | What to expect |
|---|---|---|
| Waits for the network or disk | Default build, `asyncio` or threads | The interpreter's speed hardly matters |
| Runs Python in one thread for minutes | Default build. Try `PYTHON_JIT=1`, and keep it only if your own measurement shows a gain | In [fifteen jobs with real libraries](techniques/interpreter/jit-real-programs/README.md), the JIT made five faster, by 1.03× to 1.27×, and six slower, most of them by 1.10× to 1.26×. It wins on a few small loops and loses on [much hot code](techniques/interpreter/jit-slowdowns/README.md). See [the JIT, in more detail](#when-the-jit-helps) |
| Splits CPU work into parts that need the same large data, or data that can't be pickled | Free-threaded build (`3.15t`) with threads | About 2× with 4 threads against one on the default build, when they [share nothing](techniques/concurrency/free-threaded-scaling/README.md). [Know what they can share](techniques/concurrency/sharing-objects/README.md). One thread takes [1.08 to 1.43 times as long](techniques/interpreter/choose-a-build/README.md) as on the default build |
| Splits CPU work into independent tasks | Default build, `ProcessPoolExecutor` or `InterpreterPoolExecutor` | About 2× with 4 workers and [tasks of 5 ms](techniques/concurrency/worker-pools/README.md), about as fast as threads on the free-threaded build. Group tasks that take less than a few milliseconds. Return totals or arrays, not thousands of objects, and let the main process work meanwhile. Interpreters can't return an instance of a class from the main script |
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
| The hottest loop consists of `d[key]` | Often a loss | [1.23× slower to read, 1.46× to write](techniques/interpreter/jit-slowdowns/README.md). But a loop of `counts[word] = counts.get(word, 0) + 1` [got faster](techniques/interpreter/choose-a-build/README.md) |

Each sign had exceptions among fifteen real jobs, so none of them replaces a test. How to test it: run the real work with `PYTHON_JIT=0` and `PYTHON_JIT=1`, for ten seconds or more each. A short test often shows only part of the difference.

## What to do instead

### Collections and algorithms

<!-- table: Collections and algorithms -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Test `x in items` more than once | Build [a set](techniques/collections/membership/README.md) once | @@ratio: 10 strings / set@@ at 10 strings, @@ratio: 100 strings / set@@ at 100 | You test one time only, or the items are a few enum members |
| Take items from the front of a list | [`deque.popleft()`](techniques/collections/queues/README.md) | @@ratio: 1,000 items waiting / deque, popleft()@@ at 1,000 items, @@ratio: 10,000 items waiting / deque, popleft()@@ at 10,000 | You need slices or access in the middle, or can keep all items: loop over the list while it grows |
| Sort to get the first few | [`heapq.nlargest`](techniques/collections/top-k/README.md) or `nsmallest` | @@ratio: largest 10 of 10,000 / heapq.nlargest(k, xs)@@ for 10 of 10,000, @@ratio: largest 10 of 10,000 orders / heapq.nlargest(k, orders, key=...)@@ with a `key` | There are only hundreds of items, or you want more than a tenth of them |
| Push negated numbers on a heap | [`heapq.heappush_max`](techniques/collections/top-k/README.md) (3.14) | @@ratio: push and pop 2,000, largest first / heappush_max(heap, x)@@ | |
| Scan a sorted list | [`bisect_left`](techniques/collections/sorted-lists/README.md) | @@ratio: find 10 positions / bisect_left(numbers, value)@@ at 10,000 items | It isn't sorted |
| Sort after each `append` | [`insort`](techniques/collections/sorted-lists/README.md) | @@ratio: add 100 numbers / insort()@@ at 10,000 items | You can add everything first, then sort once |
| Use `insort` on a list with tens of thousands of items | [`SortedList`](techniques/collections/sorted-lists/README.md) from the package `sortedcontainers` | @@ratio: add 100, then remove them, 10,000 items / SortedList.add(), remove()@@ at 10,000 items, @@ratio: add 100, then remove them, 1,000,000 items / SortedList.add(), remove()@@ at a million | You search much more often than you add |
| Sort with `cmp_to_key` | [A `key` function](techniques/collections/sort-keys/README.md), or a tuple of keys | `cmp_to_key` was @@ratio: 10,000 records / key=cmp_to_key@@ slower | The rule needs both items |
| Sort a mix of `int` and `float` | [`key=float`](techniques/collections/sort-keys/README.md) | @@ratio: 10,000 integers and floats / sorted(xs, key=float)@@ | There are integers above `2**53` |
| Group with `setdefault(key, [])` | [`defaultdict(list)`](techniques/collections/grouping/README.md) | @@ratio: group, 40 records for each key / defaultdict(list)@@ with 40 records for each key | There are only a few records for each key, or other code would add keys by looking them up |
| Count by hand | [`Counter(items)`](techniques/collections/grouping/README.md) | @@ratio: count 10,000 names / Counter(names)@@ for 10,000 items | You count about ten items, add one at a time, or need a generator expression |
| Flatten a list of lists | [`[*xs for xs in lists]`](techniques/collections/flatten/README.md) (3.15) | @@ratio: 1,000 lists of 3 / [*xs for xs in lists]@@ for lists of 3, @@ratio: 100 lists of 100 / [*xs for xs in lists]@@ for lists of 100 | You change the items on the way, or only loop over them once: nest two loops |
| Loop to compare two sets | [`a & b` and `isdisjoint`](techniques/collections/set-operations/README.md) | @@ratio: members in both sets / a & b@@ and @@ratio: any overlap, when there is none / not b.isdisjoint(a)@@ | Order matters |
| Use `old.keys() - new.keys()` or `new.items() - old.items()` | [A comprehension](techniques/collections/set-operations/README.md) | The operator was @@ratio: missing keys, 5 of 10, new has 100,000 / old.keys() - new.keys()@@ slower for 10 keys against 100,000, and @@ratio: changed items, 1% of 10,000 / dict(new.items() - old.items())@@ slower for items | You compare the keys of two dicts of about the same size |
| Compare each item with the next one by index | [`itertools.pairwise`](techniques/collections/batches-and-pairs/README.md) | @@ratio: neighboring pairs / pairwise(xs)@@ | |
| Turn a generator into a list to cut it into chunks | [`itertools.batched`](techniques/collections/batches-and-pairs/README.md) | @@ratio: batches of 1,000 from a generator / batched(rows, n)@@ for batches of 1,000, and the rows are never all in memory | You already have a list. Slicing it is faster |
| Write `sum(x for x in xs)` | [`sum(xs)`](techniques/collections/aggregation/README.md) | @@ratio: add them up / sum(xs)@@ against a loop | |
| Use `any(... for ...)` where nothing matches | [A loop](techniques/collections/aggregation/README.md) | `any` was @@ratio: is any negative? (none is) / any(x < 0 for x in xs)@@ slower | It isn't hot, or the match comes early |
| Pass a generator to `str.join` or `list` | [A list comprehension](techniques/collections/generators/README.md) | The generator was @@ratio: str.join of 100,000 / ",".join(...)@@ and @@ratio: make a list of 100,000 / list(...)@@ slower | Memory matters for the consumer, as with `sum` |
| Catch `KeyError` for keys that are often missing | [`data.get(key, default)`](techniques/collections/missing-keys/README.md) | 1.88× at 50% missing, level at 10% | Nearly every key exists: then `try` wins |
| Use a frozen dataclass as a dict key in a hot loop | [A tuple or `NamedTuple`](techniques/collections/key-types/README.md) | The dataclass was @@ratio: make a key, look it up, dataclass@@ slower than a tuple, a `NamedTuple` @@ratio: make a key, look it up, NamedTuple@@ | The lookups aren't hot, or one dict has keys of several types: `UserKey(1) == OrderKey(1)` is true for a `NamedTuple` |
| Turn a dict into a cache key | [`frozendict(d)`](techniques/collections/frozendict/README.md) (3.15) | @@ratio: look up a cached result / frozendict(d)@@, and @@ratio: look up a cached result / a frozendict you kept, the same object@@ if you keep it and use the same object again | Values can't be hashed |
| Make an object for each of 100,000 rows, only to add them up | [Add up while you read](techniques/collections/memory-order/README.md) | @@ratio: total by user, 100,000 records, added up while reading@@ without parsing, 1.15× for a whole program. Visiting a million objects in random order took @@ratio: 1,000,000 records, shuffled@@ as long as in the order they were made | Later steps need the records |
| Keep millions of numbers in a list | [`array("d")`](techniques/collections/compact-numbers/README.md) | @@memory: build, floats / array("d")@@ instead of @@memory: build, floats / list@@. After sorting, `sum()` of a million was also @@ratio: sum() of 1,000,000, sorted before / array("d")@@ faster | You calculate with them: use [NumPy](techniques/numbers/numpy/README.md) |

<!-- end -->

### Functions and objects

<!-- table: Functions and objects -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Compute the same result again | [`functools.cache`](techniques/functions/cache/README.md) or `lru_cache` | @@ratio: ten-step loop, all hits, @cache@@ for a ten-step loop | The call takes under 100 ns, or arguments rarely repeat. `cache` never forgets: for arguments from users or data, use `lru_cache(maxsize=...)` |
| Call a tiny function millions of times | [Pass a batch, or write it out](techniques/functions/calls/README.md) | @@ratio: pass the whole batch@@ and @@ratio: same code in the loop, default@@ | The function does real work |
| Test one name against many constants | [A dict](techniques/functions/dispatch/README.md): `TABLE[name]` for values, or a dict of functions if the branches hold code | Values: @@ratio: six names, mixed, TABLE[name]@@ for six names, @@ratio: thirty names, TABLE[name]@@ for thirty. Code: @@ratio: thirty names, each with its own code, the dict of functions@@ for thirty | There are only a few branches with code, or the first one nearly always matches |
| Test `isinstance(x, P)` with a `runtime_checkable` protocol | [Test the class, or call a method that all classes have](techniques/functions/type-checks/README.md) | @@ratio: protocol with attributes, all match@@ if the protocol has attributes, @@ratio: protocol with only methods, all match@@ if it has only methods. But @@ratio: protocol with only methods, none match@@ for objects that don't match | You must accept classes you don't know |
| Use `functools.singledispatch` in a hot loop | [A method on each class](techniques/functions/type-checks/README.md) | @@ratio: item.cost()@@, and @@ratio: if isinstance(...)@@ with `if isinstance(...)` | You can't change the classes |
| Enter a `@contextmanager` in a hot loop | [A class with `__enter__` and `__exit__`](techniques/functions/context-managers/README.md) | @@ratio: class with __enter__@@, and @@ratio: one instance of the class@@ if you enter one instance again and again | The body does I/O |
| Read a `@property` in a hot loop | [A plain attribute](techniques/objects/attribute-access/README.md), set in `__init__` | A property took @@ratio: read, @property, default@@ as long, @@ratio: read, @property, JIT@@ with the JIT. So did a `cached_property` after its first read: @@ratio: read, @cached_property, computed before@@ | The value can change. If it is expensive and rarely needed, `cached_property` saves the computation |
| Turn text into an enum member with `Status(text)` | [A dict from value to member](techniques/objects/enums/README.md) | @@ratio: text to member, BY_VALUE[text]@@, or @@ratio: split a line, BY_VALUE[text]@@ with splitting the line | It runs a few times for each request |
| Combine enum flags with `\|` in a hot loop | [Combine them once](techniques/objects/enums/README.md), and test with `in` | Combining and testing took @@ratio: combine two flags and test one, Flag@@ as long as with integers, `in` alone @@ratio: Access.WRITE in READ_WRITE@@ | You test for any of several flags: that is `&`, while `in` means all |
| Call `dataclasses.asdict` for many records | [Write out the dict](techniques/objects/to-dict/README.md) | 9×, and 6× with nested records | You convert a few |
| Create many small records | [`@dataclass(slots=True)`](techniques/objects/construction/README.md) | @@memory: two fields, @dataclass(slots=True)@@ instead of @@memory: two fields, class@@ for 1,000 with two fields, @@memory: ten fields, @dataclass(slots=True)@@ instead of @@memory: ten fields, @dataclass@@ with ten | You add attributes later, or use `cached_property` |
| Use `frozen=True` on records made in bulk | [`msgspec.Struct` with `frozen=True`](techniques/objects/construction/README.md), a tuple, or leave it out | Against a class, frozen was @@ratio: 1,000 records, @dataclass(slots=True, frozen=True)@@ slower to create and a frozen `Struct` @@ratio: 1,000 records, msgspec.Struct@@ faster. For 300,000 records: @@ratio: 300,000 records, frozen@@ and @@ratio: 300,000 records, msgspec.Struct@@ | You create few. Without `frozen=True` a dataclass can't be a dict key or go into a set |
| Call `copy.deepcopy` | [Copy the known shape by hand](techniques/objects/copying/README.md), or use the young package `copium` | @@ratio: 100 records, by hand@@ by hand, @@ratio: 100 records, copium.deepcopy@@ with `copium`, @@ratio: 100 records, pickle@@ with pickle | By hand: objects are shared inside the data. Pickle: it holds long strings, which made pickle @@ratio: 100 records with 20 kB of text, pickle@@ than `deepcopy` |

<!-- end -->

### Text and bytes

<!-- table: Text and bytes -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Join three or more strings with `+` | [An f-string](techniques/strings/formatting/README.md) | @@ratio: f-string against +, five strings@@ for five strings, @@ratio: f-string against +, three strings@@ for three. With numbers it is level with `%` | There are only two strings, or it is a log message or SQL |
| Build a string with `+=` in a loop | [`"".join([... for x in xs])`](techniques/strings/build/README.md) | @@ratio: join with a comprehension against text += f"...", make 1,000 pieces@@ when the loop makes the pieces, @@ratio: "".join(pieces) against text += piece, 1,000 ready pieces@@ if they are in a list already | There are only a few pieces: use an f-string |
| Grow a string with `self.text += piece`, or with `text = text + a + b` | [Keep a list of parts](techniques/strings/build/README.md) | On an attribute it was @@ratio: self.text += against text +=, make 10,000 pieces@@ than on a plain local variable at 10,000 pieces, and gets worse with length | |
| Search for fixed text with `re` | [`in`, `startswith`, `partition`](techniques/strings/methods-before-regex/README.md) | @@ratio: in against pattern.search, contains, 1,000 lines@@, @@ratio: startswith against prefixmatch@@ and @@ratio: partition against pattern.search, extract a field@@ on lines of up to 90 characters. Less in one long text | The format varies |
| Run a pattern on each line | [`pattern.findall(text)`](techniques/strings/methods-before-regex/README.md) | @@ratio: findall against pattern.search@@ | You need to know the line of each match, or the pattern has `\s` or `[^...]`, which run on into the next line. If you make an object from every match anyway, the matching hardly counts |
| Delete or swap several characters in ASCII text | [`text.translate(table)`](techniques/strings/replace-characters/README.md) | @@ratio: translate against five .replace() calls, delete five vowels@@ for five vowels | The text may hold other characters, or a replacement is longer than one character: then chain `.replace()` |
| Escape HTML | [`html.escape`](techniques/strings/replace-characters/README.md), or the package `markupsafe` | `markupsafe` was @@ratio: markupsafe against html.escape, many matches@@ with many matches | The text goes into a script, a style or the address of a link. Escaping doesn't make it safe there |
| Nest quantifiers, as in `(\w+\s?)+` | [Possessive `++`, with `fullmatch` or `match`](techniques/strings/regex-backtracking/README.md) | Exponential time becomes linear for one attempt. `search` makes many, and still took @@time: safe.search, 10,000 characters@@ for 10,000 characters | You must search long texts from users: use the package `google-re2` |
| Take pieces off the front of large `bytes` in a loop | [`memoryview`](techniques/bytes/memoryview-slices/README.md) | @@time: memoryview, shorten 6.25 MiB@@ in place of @@time: bytes, shorten 6.25 MiB@@ for 6.25 MiB | You only send it all: use `sock.sendall(data)` |
| Cut large `bytes` into pieces | [`memoryview`](techniques/bytes/memoryview-slices/README.md) | For 64 KiB pieces @@ratio: memoryview against bytes, cut 64 KiB pieces@@ for the cut alone, @@ratio: memoryview against bytes, cut and write 64 KiB pieces@@ with writing them to a file | Pieces are small, or you do much work with each, such as hashing |
| Turn a `bytearray` into `bytes` | [`buffer.take_bytes()`](techniques/bytes/take-bytes/README.md) (3.15) | For 1 MiB @@ratio: take_bytes against bytes(buffer), 1 MiB@@, and 1.70× on an M3 Max. Only @@ratio: take_bytes against bytes(buffer), 4 KiB@@ for 4 KiB | Later code still uses the buffer: `take_bytes()` empties it. Or you can join chunks instead, which was faster still |
| Decode fixed-size records | [`Struct.iter_unpack`](techniques/bytes/binary-records/README.md) | @@ratio: iter_unpack against struct.unpack on slices, 5,000 records to tuples@@ against `struct.unpack` for each record | You only calculate with the values: `np.frombuffer` was @@ratio: NumPy against the iter_unpack loop, 100 records@@ for 100 records and @@ratio: NumPy against the iter_unpack loop, 5,000 records@@ for 5,000 |
| Encode or decode many megabytes as base64 | [`pybase64`](techniques/bytes/text-encodings/README.md), a package. For a `str`, its `b64encode_as_string` | @@ratio: pybase64.b64encode against base64.b64encode, default@@ and @@ratio: pybase64.b64decode against base64.b64decode, default@@ for 64 KiB | The data is small |

<!-- end -->

### Numbers

<!-- table: Numbers -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Calculate with a hundred numbers or more | [NumPy](techniques/numbers/numpy/README.md) | @@ratio: 100 numbers, a * 2.0 + 1.0@@ at 100, @@ratio: 100,000 numbers, a * 2.0 + 1.0@@ at 100,000, @@ratio: 5,000,000 numbers, a * 2.0 + 1.0@@ at five million | You convert back and forth, or loop over the array |
| Loop over a NumPy array | [`array.tolist()` first](techniques/numbers/numpy/README.md) | The array was @@ratio: Python loop, for x in a@@ slower than a list | You can vectorize |
| Call `statistics.mean` | [`statistics.fmean`](techniques/numbers/statistics/README.md) | @@ratio: mean of 1,000, fmean@@ | The result must be exact, or the numbers are `Fraction` or `Decimal` |
| Call `statistics.stdev` for many groups | [`math.dist(xs, [mean] * n) / math.sqrt(n - 1)`](techniques/numbers/statistics/README.md) | @@ratio: standard deviation of 1,000, math.dist@@, and @@ratio: standard deviation of 10, math.dist@@ for ten numbers | The result must be exact |
| Write a dot product | [`math.sumprod`](techniques/numbers/math-functions/README.md) (3.12) | @@ratio: dot product, math.sumprod@@, and @@ratio: prices × quantities, math.sumprod@@ for floats times integers | The numbers are `Decimal` or `Fraction` |
| Count bits, take a power with a modulus | [`x.bit_count()`, `pow(a, b, m)`](techniques/numbers/math-functions/README.md) | Bits @@ratio: count set bits, x.bit_count()@@. Power @@ratio: power, exponent 50, pow(a, b, m)@@ for an exponent of 50, @@ratio: power, exponent 6,789, pow(a, b, m)@@ for 6,789 | You only square: `a * a % m` is faster |

<!-- end -->

### Files and data formats

<!-- table: Files and data formats -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Write many short lines | [Join them and write once](techniques/io/write-lines/README.md) | 2.24× | Someone watches the output |
| Read lines to filter them | [Open in binary mode](techniques/io/read-lines/README.md) | @@ratio: line by line, binary file@@, and more with other characters than ASCII or with `\r\n` | You need `str` for every line. `\r\n` stays as it is |
| Search a large file line by line for a fixed text | [Search the bytes](techniques/io/search-large-file/README.md) with `mmap` and `find`, or in pieces of 1 MiB | @@ratio: one text, near the end, mmap.find@@, and @@ratio: ten log words, mmap.find for each@@ for ten words. One regular expression for all of them is much faster if they start the same, and much slower if they start with letters that are common in the file | You need to look at every line. Don't use `mmap` if the file can get truncated |
| Call `json.loads` or `json.dumps` with options in a loop | [One `JSONDecoder` or `JSONEncoder`](techniques/io/json-dump/README.md) | 1.99× and 1.51×. Each call with an option creates a new one | |
| Call `json.dump(data, file)` | [`file.write(json.dumps(data))`](techniques/io/json-dump/README.md) | 5.62× | The text doesn't fit in memory |
| Spend much of the time in `json` | [orjson or msgspec](techniques/io/json-encoders/README.md) | Writing 6.13× and 4.07×, reading 2.15× and 2.24×, or 2.58× into typed objects | Integers can have more than 64 bits: `orjson.loads` rounds them without an error |
| Compress with gzip | [`compression.zstd`](techniques/io/zstandard/README.md) (3.14) | @@ratio: compress log lines, zstd level 3@@ to compress, @@ratio: decompress log lines, zstd.decompress@@ to decompress. Set `checksum_flag` for files you keep, because gzip has a checksum and zstd doesn't | The reader needs gzip. Then the package `isal` is @@ratio: compress log lines, isal level 1@@ faster |
| Compress many small, similar messages | [One `ZstdCompressor` with a trained dictionary](techniques/io/zstd-dictionaries/README.md) | 42% of the size, where zstd alone kept 99%. @@ratio: compress, one ZstdCompressor(zstd_dict=d)@@ faster than `zstd.compress` for each | You can put many messages into one frame, which was smaller and faster still |
| Read many small Zstandard messages | [One `ZstdDecompressor` of the package `zstandard`](techniques/io/zstd-dictionaries/README.md) | @@ratio: decompress, zstandard, one ZstdDecompressor(dict_data=d)@@ against `zstd.decompress` for each | You need the free-threaded build, which has no wheel yet |
| List a folder and test each path | [`os.scandir`](techniques/io/directories/README.md), or `path.info.is_file()` (3.14) to keep `Path` objects | @@ratio: list the files, os.scandir, is_file@@, and @@ratio: list the files, info.is_file@@ with `info` | The folder is small |
| Use `Path.rglob` on a large tree | [`os.walk` or `Path.walk`](techniques/io/directories/README.md) | @@ratio: every file matches, os.walk with os.path.join@@ and @@ratio: every file matches, Path.walk@@ | You also want folders that match |
| Join paths in a hot loop | [Strings, not `Path`](techniques/io/path-strings/README.md) | 72.0× | You open each file |
| Commit each inserted row | [`executemany` in one transaction](techniques/io/sqlite-inserts/README.md) | @@ratio: 500 rows, executemany@@ | Each row must survive a crash. With `autocommit=True` or `isolation_level=None`, run `BEGIN` and `COMMIT` yourself |
| Need many small SQLite commits | [`PRAGMA journal_mode=WAL`](techniques/io/sqlite-wal/README.md) | 8× with one row in each. With `synchronous=NORMAL` 60 to 80×, but a power failure can undo the last commits | The file is on a network drive |
| Read CSV with `DictReader` | [`csv.reader` and a column index](techniques/io/csv-rows/README.md) | @@ratio: 4 columns, column index@@ with 4 columns, @@ratio: 20 columns, column index@@ with 20 | Rows vary in length. Skip the blank lines yourself |
| Parse dates with `strptime` | [`datetime.fromisoformat`](techniques/io/timestamps/README.md). If the format isn't ISO 8601, rearrange the text first | @@ratio: parse 2026-12-30T12:00:00, fromisoformat@@, and @@ratio: parse 30/Dec/2026:12:00:00, rearrange@@ for `30/Dec/2026:12:00:00` | The width of the parts varies |
| Format the time of every record to group them | [Count by date and hour](techniques/io/timestamps/README.md), and format each group once | @@ratio: count by hour, count (date, hour)@@, and @@ratio: count by hour, count text[:13]@@ by slicing ISO text | |
| Log with an f-string | [`logger.debug("saved %s", x)`](techniques/io/disabled-logging/README.md) | When the level is off, @@ratio: a small dict, value as argument@@ for a small dict, @@ratio: a short string, value as argument@@ for a short string | The message is always logged |
| Pickle large buffers | [`pickle.dump` straight to the file, or `buffer_callback=`](techniques/io/pickle-buffers/README.md) for a channel of your own | @@ratio: through a file, dump and load@@ through a file, @@ratio: through a socket, buffer_callback@@ through a socket | `multiprocessing` does the pickling |

<!-- end -->

### Threads, processes and asyncio

<!-- table: Threads, processes and asyncio -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Share a counter, list or object between threads | [Local results, combined at the end](techniques/concurrency/shared-state/README.md), made inside the thread | FT: a lock for each step took @@ratio, FT: count, "4 threads, lock for each step"@@ as long as one thread | The default build, without a lock for each step |
| Read a float, string or large integer that was made at run time from a shared list, dict, object or global | [Copy it to a local variable before the loop](techniques/concurrency/sharing-objects/README.md), or give each thread its own | FT: four threads were @@ratio: add a global float, 4 threads@@ slower than one, and @@ratio: add a global float, copied to a local first@@ faster with a local copy | It is a constant in the source code, or an integer up to 1,024 |
| Let threads look up strings in one dict or set | [Intern its keys with `sys.intern`](techniques/concurrency/sharing-objects/README.md), or use a local `frozenset` | FT: @@ratio: look up a name in a dict, 4 threads@@ slower than one thread, and @@ratio: look up a name in a dict, keys interned@@ faster with interned keys | The values are floats or strings made at run time: then let each thread build the dict itself, for example parse the file again. A copy, even `deepcopy`, still shares them. Interned strings are never freed on FT |
| Keep handlers in a shared dict | [`if name == ...`, or a tuple of functions](techniques/concurrency/sharing-objects/README.md) | FT: @@ratio: call a handler, 4 threads, HANDLERS[name](techniques/concurrency/sharing-objects/x)@@ slower than one thread with a dict, @@ratio: call a handler, a tuple of functions@@ faster with the tuple | There are many names: then number them and use the tuple, which works only for functions at the top level of a module |
| Call one cached function from many threads | [A cache for each thread](techniques/functions/cache/README.md) | FT, for a ten-step loop: one cache for all was @@free-threaded, four threads, one @cache for all threads, against no cache@@, and one for each thread @@the same, a @cache for each thread@@ | The function takes more than a few microseconds |
| Send tiny tasks to a pool | [Groups of tasks](techniques/concurrency/worker-pools/README.md): `map(..., chunksize=n)` for processes, `batched` for threads and interpreters | At 20 µs a task, processes were @@ratio: 1,000 tasks, "ProcessPoolExecutor"@@ slower than a loop one by one, and @@ratio: 1,000 tasks, "ProcessPoolExecutor, chunksize="@@ faster in groups | Each task takes a few milliseconds |
| Start a pool in a short program | [Make imports lazy that the tasks don't use](techniques/concurrency/start-workers/README.md), and reuse the pool | Starting four workers took 102 ms, 71.1 ms with lazy imports, and 13.9 ms with `fork` | The pool lives for minutes. Don't `fork` a program that has threads |
| Send megabytes of data to a worker | [`SharedMemory` for a process](techniques/concurrency/large-arguments/README.md), closed and unlinked afterwards, or a `memoryview` for an interpreter | Handing over 16 MiB took @@time: 16 MiB, one byte, "process, bytes"@@ pickled, @@time: 16 MiB, one byte, "process, new SharedMemory"@@ in shared memory and @@time: 16 MiB, one byte, "interpreter, memoryview"@@ as a `memoryview` | The worker can read it itself, or a process gets less than about @@size from which "process, new SharedMemory" wins@@ |
| Start tasks that often finish at once | [Look in the cache first](techniques/concurrency/eager-tasks/README.md), and make tasks only for what is missing. If a library hides the check: the eager task factory (3.12), or `eager_start=True` for one task (3.14) | @@ratio: 5% have to wait, "cache first, tasks for the rest"@@ when 5% had to wait, and @@ratio: 5% have to wait, "gather(), eager_task_factory"@@ with the factory | Every task waits |
| Run an `asyncio` server with many small messages | [uvloop](techniques/concurrency/uvloop/README.md) | 1.15× to 1.31× for an echo server, in CPU time | Handlers do more than a few microseconds of work. The saving is about 1.4 µs for each message |
| Pass many items through `queue.Queue` | [`queue.SimpleQueue`](techniques/concurrency/simple-queue/README.md), or batches of 100 items | @@ratio: 10,000 items, "queue.SimpleQueue"@@, and @@ratio: 10,000 items, "queue.Queue, 100 items in each put"@@ with batches | The consumer usually waits for the next item. If you need `maxsize` or `join()`, use batches |
| Let threads share one generator | [Hand out batches](techniques/concurrency/shared-iterators/README.md): `pool.map(f, batched(rows, 200), buffersize=8)` (3.14), or `threading.serialize_iterator` (3.15) for your own threads | FT, with about @@time per item: 300 steps, default, "one thread, no lock" / 2,000@@ of work for each item: @@ratio, FT: 300 steps, "executor.map over batches"@@ and @@ratio, FT: 300 steps, "serialize_iterator over batches"@@ with four threads | The items are cheap to process: one thread was faster. Or they are in a list: split it |
| Leave out a subprocess timeout for speed | [`run(..., timeout=60)`](techniques/concurrency/subprocess-wait/README.md) | No delay any more since 3.15 | |

<!-- end -->

### Startup and memory

<!-- table: Startup and memory -->

| When you | Do this | Gain | Unless |
|---|---|---|---|
| Import modules that many runs don't use | [`lazy import`](techniques/startup/lazy-imports/README.md) (3.15), or import inside the function that needs it | @@ratio: lazy import, unused@@ faster start in one example, either way | Importing has effects you rely on |
| Want to know what that would save | [`-X lazy_imports=all`](techniques/startup/lazy-imports-everywhere/README.md) | 1.17× for `python -m asyncio --help` | As a permanent setting for code you didn't test |
| Build a container image, or install for a user who can't write there | [`python -m compileall`](techniques/startup/interpreter-options/README.md) for the standard library and your packages | Without `.pyc` files `import asyncio` took @@ratio: import asyncio, no .pyc files@@ as long | The program runs for hours and its start doesn't matter |
| Build a large structure that stays | [`gc.disable()`, load, `gc.enable()`, `gc.collect()`, `gc.freeze()`](techniques/interpreter/pause-gc/README.md), all of them and in this order | @@ratio, default: json.loads 50,000, "gc.disable(), then collect and freeze"@@ for `json.loads` of 50,000 records, FT @@ratio, FT: the same@@. @@ratio, default: build, "gc.disable(), then collect and freeze"@@ for bare dicts and lists, FT @@ratio, FT: the same@@ | The load is small, or the code creates many cycles |
| Go many times over objects of several classes, or over `int` and `float` mixed | [One type for each loop](techniques/interpreter/one-type-per-loop/README.md): group or convert the data once | Six classes were @@ratio: attribute, "six classes"@@ slower than one. Numbers converted to `float` were @@ratio: multiply, "converted to float before"@@ faster than mixed ones | You go over the data once or twice, or the loop body does real work |

<!-- end -->

### When one small loop is still too slow

First look for a package that does it, a better algorithm, or a function of the standard library or NumPy. Then rewrite the loop in [plain Python without hidden calls](techniques/functions/compile-one-loop/README.md), which gained 1.73× for an edit distance. Then compile that loop, with C types. The [note](techniques/functions/compile-one-loop/README.md) compares the tools.

<!-- table: When one small loop is still too slow -->

| Your loop | Compile it with | Gain | Unless |
|---|---|---|---|
| Compares texts, or does something else that many programs need | Nothing. [Look for a package](techniques/functions/compile-one-loop/README.md) | rapidfuzz computed an edit distance @@ratio: rapidfuzz against plain Python, tuned@@ faster than plain Python, and @@ratio: rapidfuzz against the fastest compiled loop@@ faster than the best loop compiled here | |
| Works on numbers in arrays | [Numba](techniques/functions/compile-one-loop/README.md) | @@ratio: Numba, prices@@, where NumPy gave @@ratio: NumPy, prices@@ | You need the free-threaded build, or NumPy 2.6 |
| Works on text, or goes into a package | [Cython with C types](techniques/functions/compile-one-loop/README.md) | @@ratio: Cython, typed against plain Python, tuned@@ for text, @@ratio: Cython, typed, prices@@ for numbers | Users must build it and have no compiler |
| Exists in C already | [cffi](techniques/functions/compile-one-loop/README.md) | @@ratio: C with cffi against plain Python, tuned@@ for text | |
| Is typed Python, or can be typed with small changes | [mypyc](techniques/functions/compile-one-loop/README.md) | @@ratio: mypyc, unchanged, prices@@ for numbers, and @@ratio: mypyc, typed against plain Python, tuned@@ for text with its native integers | |
| Is a tiny function that Python calls in a loop | [Compile the loop around it](techniques/functions/compile-one-loop/README.md) | The call alone made it @@ratio: C with cffi, tiny function@@ slower with cffi, @@ratio: C with ctypes, tiny function@@ with ctypes | |

<!-- end -->

The gains for text are against the better Python version. Compiled loops, also those from Numba, don't check indexes and integer sizes unless you do it: test them with empty and wrong input.

On the free-threaded build, check `sys._is_gil_enabled()` after the import. Cython modules turn the GIL back on unless they are compiled with `freethreading_compatible=True`.

## Advice to drop

These tips are common, and were wrong or not worth it when measured on 3.15.

<!-- table: Advice to drop -->

| Old advice | Measured on 3.15 |
|---|---|
| Hoist methods: `append = out.append` | [Slower](techniques/old-advice/hoisted-methods/README.md) for `append`: @@ratio: append hoisted against out.append(x)@@, and @@ratio: append hoisted against out.append(x), JIT@@ with the JIT. Little difference for other methods |
| Copy globals and built-ins into locals | [No difference](techniques/old-advice/local-copies/README.md) worth having. For `math.sqrt` in a hot loop, `from math import sqrt` at the top does most of it: @@ratio: from math import sqrt against math.sqrt(x)@@. The exception is a [number or string made at run time](techniques/concurrency/sharing-objects/README.md) that several threads read on FT |
| `+=` on a string copies it every time | [Not for a plain local variable](techniques/strings/build/README.md) and `text += piece`. `join` is still faster. Attributes, globals and variables that an inner function uses are still a trap |
| A comprehension is much faster than `append` | [@@ratio: comprehension against append loop, a list of x * 2@@](techniques/old-advice/append-loops/README.md) for a multiplication, @@ratio: comprehension against append loop, a list of str(x)@@ with a call. Still worth it for sets, @@ratio: comprehension against add loop, a set@@, and on FT: @@ratio: comprehension against append loop, a list of x * 2, free-threaded@@ |
| `map(lambda ...)` beats a comprehension | [The slowest choice](techniques/old-advice/append-loops/README.md) on every build |
| `enumerate` is faster than indexing | [@@ratio: enumerate against range(len(xs)), index and item@@](techniques/old-advice/small-idioms/README.md) when the loop uses the item once, and @@ratio: enumerate against range(len(xs)), the item twice@@ when it uses it twice. Still clearer |
| `__slots__` makes attribute access faster | [Within noise](techniques/objects/attribute-access/README.md) for reading. It saves memory |
| `match`, or a dict of handlers, is faster than `if`/`elif` | [`match` took](techniques/functions/dispatch/README.md) @@ratio: six names, mixed, match@@. A dict of handlers was @@ratio: six names, each with its own code, the dict of functions@@ for six names. It pays off with dozens, or when you only look up a value |
| A list beats a set for a handful of items | [Not for strings](techniques/collections/membership/README.md): with two, the set won or was level. For enum members it is true: the set was @@ratio: 2 enum members / set@@ slower |
| `try` is always cheaper than testing first | [Only when failures are rare](techniques/collections/missing-keys/README.md) |
| Use generators for speed | They [save memory](techniques/collections/generators/README.md). For `sum`, the generator was @@ratio: sum of 10 / sum(...)@@ slower with ten values, level with 100,000 and @@ratio: sum of 5,000,000 / sum(...)@@ faster with five million |
| Always use `translate` for escaping | [Chained `.replace()` won](techniques/strings/replace-characters/README.md) as soon as one character near the start needed it, and in text that isn't ASCII |
| uvloop makes `asyncio` 2 to 4 times faster | [1.15× to 1.58×](techniques/concurrency/uvloop/README.md) here, and hardly noticeable once the handlers do some work |
| Use `mmap` to read lines faster | [A plain loop over the file](techniques/io/read-lines/README.md) in binary mode was faster |
| `PRAGMA synchronous=OFF` is the way to fast SQLite writes | [A write-ahead log with `NORMAL`](techniques/io/sqlite-wal/README.md) was faster than `OFF` alone for small commits, and can't corrupt the file in a power failure. `OFF` on top of it saves little time |
| `Decimal` is too slow, so count money in integer cents | [Rarely worth it](techniques/numbers/decimal/README.md): cents were @@ratio: read, multiply, add, write the total, integer cents@@ faster to read and add up, which saves @@seconds: for a million prices@@ for a million prices, and @@ratio: write a price, integer cents@@ slower to write. They pay off if you calculate with the same millions of prices again and again: @@ratio: multiply and add, math.sumprod(cents, quantities)@@ with `math.sumprod` |
| Run with `-O` or `-OO` | [Removes asserts and `if __debug__:` blocks](techniques/startup/interpreter-options/README.md), and with `-OO` docstrings. Nothing gets faster by itself, and the start takes @@ratio: import asyncio, python -OO, only normal .pyc files exist@@ as long if only the normal `.pyc` files exist |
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
| `base64` with base 32 and base 85 | [More than 100× and 35×](techniques/bytes/text-encodings/README.md) for 64 KiB |
| `bytes.hex`, `binascii.hexlify` | [6 to 9×](techniques/interpreter/stdlib-since-3.14/README.md) for 64 KiB, nothing for a short digest |
| `date.today()` | [About 5×](techniques/interpreter/stdlib-since-3.14/README.md) |
| `csv.Sniffer().sniff()` | [3.2 to 3.7×](techniques/interpreter/stdlib-since-3.14/README.md) |
| `base64.b64encode`, `b64decode` | [2.4 to 2.7× and 1.6 to 2.0×](techniques/bytes/text-encodings/README.md) for 64 KiB |
| `json.dumps` of ASCII strings without quotes or line breaks | [About 1.8×](techniques/interpreter/stdlib-since-3.14/README.md), and nothing clear with a quote in each |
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

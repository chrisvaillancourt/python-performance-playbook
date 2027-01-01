# Review: functions, objects, numbers, startup, profiling

Measured with CPython 3.15.3 on the shared four-core VM (default build unless a line says otherwise). Variants took turns, and the numbers are the minimum or median of several rounds. Pairs such as "1.69× and 1.71×" are two separate runs. All scripts are in `SCRATCH/reviews/functions`; `turns.py` is the timer they share.

Findings 1 to 8 can lead a reader to a wrong decision. 9 to 15 are wrong or overstated claims with a smaller effect. 16 to 18 are small.

## 1. The profiler command shows neither threads nor worker processes

- **Where:** `profiling/sampling-profiler`: `python -m profiling.sampling run app.py`, and "A process in production is slow. Attaching needs no restart and no change to the code." GUIDE.md repeats it in rule 1 ("Run `python -m profiling.sampling run app.py`, and work on what it shows") and in the first two rows of "Measure first".
- **Problem:** By default only the main thread is sampled, and child processes are not profiled. For a threaded server, a thread pool or a process pool, which this playbook recommends elsewhere, the table says that the program waits. Neither page mentions `-a` or `--subprocesses`. Attaching also needs the same minor version of Python on both sides, so a 3.14 service can't be profiled from 3.15.
- **Evidence:** The docs list "Default for `--all-threads`: Main thread only" and say that both processes "must run the same Python minor version". `threaded_app.py` does all its work in two pool threads. `run` gave 98.4% to `Condition.wait` and didn't list the hot function at all. `run -a` gave 65.7% to `hot`. `pool_app.py` (`ProcessPoolExecutor`) gave 82.8% to `Condition.wait`, also without the hot function. Attaching to a 3.14 process ended with "Can't attach from a Python 3.15 process to a Python 3.14 process".
- **Status:** confirmed.
- **Fix:** Put `-a` into the commands for `run` and `attach` in the note and in GUIDE.md. Add: "Without `-a` you see the main thread only, and without `--subprocesses` no worker processes. Both sides must run the same minor version, so this works for services on 3.15." `--async-aware` can't be combined with `-a`.

## 2. Copying: a drop-in `deepcopy` in C is missing, and pickle can be far slower than `deepcopy`

- **Where:** `objects/copying`: title "Copy by hand instead of with `deepcopy`", "When you don't [know the shape], a pickle round trip was 3.19× faster than `deepcopy`", and `# any shape, if everything can be pickled`. GUIDE.md: "10.15×; pickle 3.19×".
- **Problem:** (a) The package `copium` (0.1.2, wheels for 3.15 and 3.15t) replaces `copy.deepcopy` and was as fast as the hand-written copy. It kept shared and recursive objects, and honored `__deepcopy__`. That removes the main reason to copy by hand. (b) Pickle copies every string, and `deepcopy` shares them. The 100 records hold only strings of a few characters, and `"a"` and `"b"` are the same two objects in every record, which pickle stores once. With long text, pickle loses badly.
- **Evidence:** `copying.py` and `copium_check.py`, time relative to `copy.deepcopy` (two runs):

  | Data | pickle | copium | by hand |
  |---|---|---|---|
  | the note's records | 0.31, 0.32 | 0.09, 0.10 | 0.10, 0.10 |
  | records with their own text of about 220 characters | 0.45, 0.45 | 0.10, 0.11 | 0.10, 0.10 |
  | records with 20 kB of text | **6.9, 5.5** | 0.10, 0.10 | 0.13, 0.14 |
  | one small nested settings dict | 0.60, 0.57 | 0.10, 0.10 | |
  | 100 dataclass instances | 0.41, 0.40 | 0.20, 0.20 | |

  On the free-threaded build copium took 0.21 of the time, by hand 0.12. The note names "default settings" as a use, and there pickle gains only 1.7×.
- **Status:** confirmed. I didn't review copium's own code or history. It is at version 0.1, and the note should say so.
- **Fix:** Add `copium.deepcopy(records)` as a variant, and a case with long text. Text: "If you can add a package, `copium.deepcopy` is as fast as the comprehension and works for any shape. Without one, pickle is 1.7× to 3× faster for small values, but 5× to 7× slower than `deepcopy` when the records hold kilobytes of text, because it copies every string." GUIDE.md: "`copium`, or copy the known shape by hand", and add "Long strings" to the exceptions for pickle.

## 3. `cached_property` is hardly faster to read than the property it should replace

- **Where:** `objects/attribute-access`: "or use `functools.cached_property`, which stores the result as a plain attribute after the first read". GUIDE.md: "Read a `@property` in a hot loop | A plain attribute or `cached_property`".
- **Problem:** The note didn't measure this. Once the value is cached, the read costs about as much as a cheap property. `cached_property` saves the computation, not the access. It also adds 64 bytes to each object and raises `TypeError` in a class with `slots=True`, which the next note recommends.
- **Evidence:** `attribute_read.py`, relative to a plain attribute:

  | | `@property` | `cached_property`, already computed | plain attribute after `vars(obj)` |
  |---|---|---|---|
  | default | 1.74, 1.82 | 1.71, 1.69 | 1.63, 1.59 |
  | free-threaded (one run) | 1.82 | 1.63 | 1.62 |
  | JIT (one run) | 2.33 | 2.39 | 2.09 |

  `attribute_dis.py`: a plain read becomes `LOAD_ATTR_INSTANCE_VALUE`, and a read of a cached property stays at the unspecialized `LOAD_ATTR`. Size for each object: 80 bytes before the first read, 144 after. Calling `vars(obj)` on a plain object has the same effect, and the reads of that object then take 1.6× as long.
- **Status:** confirmed.
- **Fix:** Add `cached_property` as a third read variant. GUIDE.md: "A plain attribute, set in `__init__`", and "`cached_property` only if computing the value is the expensive part". Mention that `vars(obj)` and `obj.__dict__` slow down later reads.

## 4. `math.sumprod` doesn't fall back for a mix of `int` and `float`

- **Where:** `numbers/math-functions`, "Don't use it when": "The numbers mix types, or are neither `int` nor `float`. `sumprod` then falls back to a slower path."
- **Problem:** Wrong for 3.15. The C code handles `float * int` in the fast path on purpose, and its comment names "price times quantity". The note tells readers to avoid it for its most common use, where it is 3× faster.
- **Evidence:** `Modules/mathmodule.c`, lines 2259 to 2291: `else if (p_type_float && (PyLong_CheckExact(q_i) || PyBool_Check(q_i))) { /* We care about float/int pairs ... such as price times quantity */`. `mathf.py`: 9.4 ns for each pair of floats, 10.6 ns for float × int, 11.3 ns for a list that alternates `int` and `float`. In both runs, all three were 2.8× to 3.2× faster than the loop.
- **Status:** confirmed.
- **Fix:** "The numbers are neither `int` nor `float`, such as `Decimal` or `Fraction`. A mix of `int` and `float` is fine." Also add the best version without the new function, `sum(map(operator.mul, xs, ys))`. It took 0.59 to 0.62 of the loop's time, so `sumprod` is about 1.7× faster than that, not 2.84×.

## 5. `pow(a, b, m)` is 461× faster only for an exponent of 6,789

- **Where:** `numbers/math-functions`: "`pow(a, b, m)` was 461× faster than `a**b % m`". GUIDE.md: "4.46× and 461×", and the "Unless" column is empty.
- **Problem:** The ratio is set by the exponent and can be made any size. Up to an exponent of about 50, `pow` with a modulus is level or slower, and for a square or a cube plain multiplication is clearly faster.
- **Evidence:** `mathf.py`, time of `pow(a, b, m)` relative to `a**b % m`: b = 2: 1.13 and 1.13. b = 3: 1.21 and 1.19. b = 10 with a 61-bit modulus: 1.20 and 1.23. b = 50: 1.19 and 1.12. b = 200: 0.45 and 0.40. `a * a % m` took 25 and 28 ns where `pow(a, 2, m)` took 37 and 42 ns (1.5×).
- **Status:** confirmed for the missing crossover and for `a * a % m`. The losses of 1.1× to 1.2× are a suspicion to be measured.
- **Fix:** Make `CASES` with b = 2, 50, 200 and 6,789. GUIDE.md: "Unless the exponent is small: under about 100 it makes no difference, and `a * a % m` is faster than `pow(a, 2, m)`."

## 6. `math.dist` is compared with a slow baseline, and its tuples are made outside the timing

- **Where:** `numbers/math-functions`: "`math.dist(a, b)` was 2.49× faster than writing out the square root."
- **Problem:** `distance_by_hand` squares with `(x2 - x1) ** 2`. Code written for speed uses `dx * dx`, which is twice as fast. And `dist` gets two ready tuples, while the points of a program are often objects or separate coordinates.
- **Evidence:** `mathf.py`, 3D, two runs: `**2` 260 and 150 ns, `dx * dx` 132 and 72 ns, `dist` with ready tuples 104 and 59 ns, `dist` with tuples made from coordinates 148 and 84 ns, `hypot` of the differences 137 and 78 ns. So `dist` is 1.2× to 1.4× faster than good code when the points are tuples already, and about 1.1× slower when they aren't.
- **Status:** the 2× handicap of the baseline is confirmed. The remaining differences are under 1.5×.
- **Fix:** Use `dx * dx + dy * dy + dz * dz` as the baseline. Text: "`math.dist(a, b)` is shorter, and a little faster if the points are tuples already."

## 7. The example filter for lazy imports does the opposite for some modules

- **Where:** `startup/lazy-imports-everywhere`, `only_ours` with the comment "make only your package's imports lazy": `return importer.startswith("yourtool.")`.
- **Problem:** Three mistakes. (a) The filter is asked about explicit `lazy import` statements too, and `False` makes them eager. So this filter switches off the lazy imports of every library, and those in your entry point. (b) `yourtool/__init__.py` runs under the name `yourtool`, without the dot, so the imports there stay eager. (c) The importer can be `None`, and then the import raises `AttributeError`.
- **Evidence:** `Doc/library/sys.rst`: "called for every potentially lazy import", "`False` to force an eager import", "or `None` if its globals do not contain `__name__`". In `lazy/filt/main.py`, `lazy import email.message` in the entry point and `lazy import unittest.mock` in a library stay unloaded without the filter. Both are **loaded** with it, and so is `sqlite3` from `yourtool/__init__.py`. `lazy/filt/none.py` ends with `'NoneType' object has no attribute 'startswith'`.
- **Status:** confirmed.
- **Fix:** Drop the filter and recommend `lazy import` inside your own package. If it stays: `(importer or "").partition(".")[0] in ("yourtool", "__main__")`, with the warning "libraries that use `lazy import` themselves become eager again". A filter can't tell the two kinds of import apart.

## 8. On the free-threaded build, a cache shared by threads loses its gain

- **Where:** `functions/cache`: the free-threaded column (4.70× and 3.92× faster) and the section "Don't use it when". GUIDE.md: "4.94× for a ten-step loop".
- **Problem:** The numbers come from one thread. With four threads that call the same cached function, a hit cost 3× to 5× as much CPU time, and the cache was no faster than calling the function again. Readers on 3.15t will decorate module-level functions, which all threads share. GUIDE.md warns about shared dicts and floats, but not about caches.
- **Evidence:** `cache_threads.py` on 3.15t, the ten-step loop, all hits, median CPU time for each call (two runs):

  | | 1 thread | 4 threads, one function | 4 threads, a copy each |
  |---|---|---|---|
  | no cache | 234, 269 ns | 238, 248 ns | 238, 258 ns |
  | `@cache` | 55, 61 ns | **281, 267 ns** | 53, 58 ns |
  | `@lru_cache(128)` | 69, 74 ns | **196, 215 ns** | 69, 72 ns |

  By the clock, four threads with one `@cache` took 115 and 113 ns for each call, against 117 and 104 ns without a cache. `_functoolsmodule.c` adds to one shared counter on every hit (`FT_ATOMIC_ADD_SSIZE(self->hits, 1)`, lines 1324 and 1428), which is a likely cause but not shown.
- **Status:** confirmed.
- **Fix:** Add to "Don't use it when": "Several threads on the free-threaded build call it all the time, and it saves less than about a microsecond. Give each thread its own cached function." Add the same exception to the GUIDE.md row.

## 9. Record types: the reason given for `__slots__` is wrong, and bulk creation was not measured

- **Where:** `objects/construction`: "`__slots__` removes the dictionary of each instance, which is where the memory goes", "A frozen dataclass is the trap: construction was 2.33× slower", "a slotted dataclass is the best general choice". GUIDE.md: "55.6 KiB instead of 94.7 KiB for 1,000", and "Use `frozen=True` on records made in bulk | Frozen was 2.33× slower to create".
- **Problem:**
  - (a) Instances have had no dictionary since 3.13, unless something asks for `__dict__`. The values sit inside the object. Slots save about 40 bytes, a little more with many fields, so the ratio depends on the number of fields. The note shows only two.
  - (b) The note is for "hundreds of thousands of records" but measures 1,000. With 300,000, most of the time goes to garbage collection and memory, and frozen costs 1.25×.
  - (c) The best fast and immutable record is missing: `msgspec.Struct`. GUIDE.md recommends this package for JSON already.
- **Evidence:** (a) `Objects/object_layout.md`: "In 3.13, the values array is embedded into the object". `sizes.py`, bytes for each record, class and slots: 2 fields 89 and 49 (1.82×), 5 fields 113 and 73 (1.55×), 10 fields 161 and 113 (1.42×), 20 fields 249 and 193 (1.29×). With 31 fields the class jumps to 1,904 bytes against 281 (6.8×). After `vars(obj)`, a two-field object takes 152 bytes, and the one with 31 fields no more than before, so it had a dictionary already. (b) `construct_bulk.py`, a fresh process for each variant, 300,000 records: frozen against class 1.26× and 1.24×. With `gc.disable()` the plain class was 2.7× faster, and frozen cost 1.91× and 1.95×. So the collector matters more here than the kind of record. (c) `construct.py`: for 1,000 records `msgspec.Struct(frozen=True)` took 0.69 and 0.72 of the time of a class, where the frozen dataclass took 2.33 and 2.44. That is 3.4× faster, with the same memory as slots. With 200,000 records it was about 3× faster than both.
- **Status:** confirmed.
- **Fix:** Replace the sentence with "`__slots__` saves 40 to 56 bytes for each instance: nearly half with two fields, a fifth with twenty. With more than about 30 fields a normal instance gets a real dictionary, and slots save most of it." Add `msgspec.Struct` and `msgspec.Struct(frozen=True)` as variants and a case with 300,000 records. Link to the note on pausing the garbage collector. Add to "Don't use it when": `slots=True` rules out `cached_property` and weak references (`weakref_slot=True` brings those back).

## 10. `-O` and `-OO` can make the start five times slower

- **Where:** `startup/interpreter-options`: "`-OO` made no difference to the start of an empty program", and the advice to use `-O` when asserts show up in a profile. GUIDE.md: "Nothing gets faster by itself".
- **Problem:** `-O` and `-OO` need their own `.opt-1.pyc` and `.opt-2.pyc` files. The benchmark ran with them in place. Where they are missing and can't be written (a read-only container, a user without write access, or `PYTHONDONTWRITEBYTECODE=1`), every start compiles every module again. The note doesn't mention compiled files at all, and they matter more than any option it measures.
- **Evidence:** `startup.py`, `import asyncio`, two runs: normal 65.6 and 64.8 ms. `-O` with only the normal `.pyc` files and none writable: 308 and 312 ms (4.7× and 4.8×). `-OO`: 312 and 306 ms. No `.pyc` files at all: 321 and 309 ms. The official Docker image deletes the `.pyc` files of the standard library when it is built (`find /usr/local ... -name '*.pyc'` in the 3.14 and 3.15 `slim-trixie/Dockerfile` of docker-library/python).
- **Status:** confirmed.
- **Fix:** Add: "What does matter is whether the compiled `.pyc` files exist. Without them, `import asyncio` took 4.8× as long. In a container, run `python -m compileall` for the standard library and your packages while you build the image, with `-o 1` if you start with `-O`, and don't rely on the first start to write them." Add a case without `.pyc` files. This deserves a row in GUIDE.md under "Startup and memory".

## 11. The dispatch benchmark has no handlers, and the exception for the JIT is wrong for many names

- **Where:** `functions/dispatch`; the code shows `handler = HANDLERS.get(command, unknown)`. GUIDE.md: "Test one value against **dozens** of constants | **A dict of handlers** | 1.36× for the last of six names ... | There are few branches, or the JIT is on".
- **Problem:** (a) `TABLE` maps names to numbers, and nothing is called. With real handlers, the call cancels the gain over code written in the branches. (b) `dict.get()` is not the fastest lookup, `TABLE[name]` is. (c) The names are the same string objects as the keys and have their hash already. Names cut from a line or a request don't. (d) For dozens of names, the dict wins with the JIT too. The note never measured more than six.
- **Evidence:** `dispatch.py` and `dispatch_many.py`, time relative to `if`/`elif`, two runs each:

  | | first | last | mixed |
  |---|---|---|---|
  | `dict.get()` as in the note | 1.35, 1.34 | 0.91, 0.74 | 0.93, 0.95 |
  | `TABLE[name]` | 1.05, 1.06 | **0.63, 0.61** | 0.81, 0.78 |
  | dict of handlers, called, against code in the branch | **1.71, 1.86** | 1.02, 1.09 | 1.34, 1.33 |
  | `dict.get()`, names from `text.split()` | 1.33, 1.36 | 0.92, 0.93 | 1.08, 1.10 |

  Against an `if`/`elif` whose branches call the same functions, the dict of handlers took 1.25 and 1.27 (first), 0.84 and 0.97 (last), 1.06 and 1.05 (mixed).

  With 30 names in an even mix and the JIT on, `dict.get()` took 0.39 to 0.44 of the time of `if`/`elif` in three runs, and 0.33 without the JIT (one run).
- **Status:** (a), (b) for the last name, and (d) are confirmed. (c) is a suspicion, because the effect is under 1.5×.
- **Fix:** Add the variants `TABLE[name]` and "dict of functions, called", and a case with 30 names. GUIDE.md: "Look up a value: `TABLE[name]`. About 3× with 30 names, and 2.4× with the JIT. With six names and a function to call, a dict gains nothing." Remove "or the JIT is on".

## 12. Lazy imports: annotations still load the module in many classes, and the version for every Python is missing

- **Where:** `startup/lazy-imports`, "Use it when: A module is imported only for annotations", and the rows "default + JIT". GUIDE.md: "6.90× faster start".
- **Problem:**
  - (a) `@dataclass`, `NamedTuple` and `TypedDict` look at the annotations when the class is created, and that loads the module. This is where many programs use imported types.
  - (b) An import inside the function that needs it saves the same time and works on every version. The note doesn't name it, although AGENTS.md asks for "the best alternative that doesn't need the new feature".
  - (c) The benchmark starts its children with `-I`, which ignores `PYTHON_JIT`. So the rows "default + JIT" in both tables ran without the JIT. The same is true of the row `python -I` under "default + JIT" in `interpreter-options`.
- **Evidence:** (a) `lazy/classes.py`, a fresh process for each: with `lazy import decimal`, a function and a plain class with the annotation leave `decimal` unloaded. `@dataclass`, `NamedTuple` and `TypedDict` load it. With `from __future__ import annotations` only `@dataclass` still does. (b) `startup.py`: top-level import 87 and 89 ms, `lazy import` 12.7 and 13.0 ms, import in the function 13.0 and 12.4 ms. (c) `PYTHON_JIT=1 python -I -c "import sys; print(sys._jit.is_enabled())"` prints `False`, and without `-I` it prints `True`.
- **Status:** confirmed.
- **Fix:** (a) "A module is imported only for annotations of functions. Dataclasses, named tuples and typed dicts load it when the class is created." (b) Add the variant "import inside the function" and say that `lazy import` is clearer but not faster. (c) Replace `-I` with `-s -P`, and let `scripts/bench.py` or the bench check the child, or remove the JIT rows.

## 13. `-X importtime`: the cumulative number is not what you save

- **Where:** `startup/find-slow-imports`: "so the numbers can be trusted" and "The second column is cumulative. Look for a large number there whose module your command doesn't need, and make it a `lazy import`". GUIDE.md links to it as the way to find slow imports.
- **Problem:** A shared dependency is charged to whichever module imports it first. If another import needs it too, making the first one lazy only moves the cost. And the first run after an install includes the time to compile every module.
- **Evidence:** `importtime.py`, two runs:

  | Import | Cumulative time shown | Saved without it |
  |---|---|---|
  | `unittest.mock`, before `asyncio` | 52 ms | 12 and 9 ms |
  | `urllib.request`, before `asyncio` and `http.server` | 28.5 ms | 3 and 6 ms |
  | `logging`, before `asyncio` | 15.5 ms | nothing |

  First run without `.pyc` files: 346 ms for `asyncio`. Second run: 57 ms.
- **Status:** confirmed.
- **Fix:** "Run it twice and read the second result. The cumulative time is the most you can save: what other imports also need stays. Time the command with and without the import before you change more."

## 14. `-X lazy_imports=all` breaks `with suppress(ImportError)`

- **Where:** `startup/lazy-imports-everywhere`: "Imports inside `try` stay eager, so the usual `try: import x / except ImportError` still works."
- **Problem:** True for `try`, but the other common spelling for optional packages breaks. An import inside `with` becomes lazy, and the error comes later, outside of `suppress`.
- **Evidence:** `lazy/with_block.py` under `-X lazy_imports=all`: the `with suppress(ImportError): import not_there` block passes, and the first use raises `ModuleNotFoundError`.
- **Status:** confirmed.
- **Fix:** Add: "An import inside `with contextlib.suppress(ImportError)` does become lazy, and fails at its first use."

## 15. NumPy: a slow list baseline, and the largest size shown is the best one

- **Where:** `numbers/numpy`: "won with 100 (2.70× faster) and won by far with 100,000 (76.8× faster)", and "because each step creates a NumPy scalar object". GUIDE.md: "2.70× at 100, 76.8× at 100,000".
- **Problem:** (a) The list comprehension computes `x * 2 + 1` for floats. GUIDE.md itself advises against mixing `int` and `float`. With `x * 2.0 + 1.0` the baseline is about 1.5× faster. (b) The gain doesn't grow from there. Beyond the processor's cache it falls. (c) Only half of the extra cost of the loop comes from creating scalars.
- **Evidence:** (a) `np_bench.py`: the version with floats took 0.65 to 0.70 of the time, at every size and in both runs. With the JIT on it was 0.55 and 0.56. So 2.70× is nearer 1.8×, and 76.8× nearer 51×. (b) `np_sizes.py`, against the note's own baseline: 115× and 122× at 100,000, 50× and 47× at a million, **17× and 22× at five million**. (c) For each item, `for v in array: pass` took 25 ns where a list took 5, and with the addition 55 ns against 13. So 21 of the 42 extra ns are for creating scalars and the rest for adding them.
- **Status:** (a) and (b) confirmed, (a) right at the limit of 1.5×. (c) is arithmetic from one script.
- **Fix:** Use `2.0` and `1.0` in all variants, and add a case with five million numbers. GUIDE.md: give the ratio for the large size as well. Text: "because each step creates a NumPy scalar object, and adding those is slower too". Also explain the JIT row, "143 µs ±24%" against 37.7 µs, or rerun it. The JIT is an unlikely cause: in 22 fresh processes, 8 of them with the JIT, I measured 31 to 46 µs (`np_bimodal.py`, `np_bimodal2.py`), but one run of `np_bench.py` on the default build gave 85 to 102 µs. When I made the C library give large blocks back after each use (`MALLOC_MMAP_THRESHOLD_=131072`), the time rose from 40 to 121 µs. So I suspect the handling of memory, and the 76.8× depends on it.

## 16. `partial` and the wrapper are charged for their keywords

- **Where:** `functions/calls`: "Compared with positional arguments, ... `functools.partial` 2.27×, and a wrapper with `*args, **kwargs` 4.90×", and "A call costs tens of nanoseconds".
- **Problem:** `partial(clamp, low=0, high=500)` and `forward(item, low=0, high=500)` pass keywords, while the baseline and the lambda pass positions. So two effects are mixed. And the note's table gives 11 ns for a call (32.4 − 21.2 µs for 1,000), not "tens". That is about as much as the work inside it, not "more", as the first sentence says.
- **Evidence:** `calls.py`, relative to positional: wrapper called with keywords 4.82 and 4.81, the same wrapper called with positions **2.50 and 2.49**. `partial` with keywords 2.23 and 2.24, `partial(clamp, Placeholder, 0, 500)` (3.14) 1.55 and 1.58. The loop without the clamp took 13.5 ns an item, with it in line 26.5, with the call 40.3.
- **Status:** the wrapper is confirmed (1.9×). `partial` is 1.4×, a suspicion.
- **Fix:** Add both variants. Text: "a wrapper with `*args, **kwargs` 2.5×, and 4.9× if it is called with keywords", "`partial` with keywords 2.3×, with `Placeholder` 1.6×", and "A call costs 10 to 15 ns".

## 17. Memory: `memray` is missing, and `ru_maxrss` can report the parent's memory

- **Where:** `profiling/tracemalloc`: "That is the tool for 'what is using all this memory'", "73.5× slower when it kept 25 frames", and "`resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` for the peak". GUIDE.md: "What uses the memory? | `tracemalloc.start()`".
- **Problem:** (a) `memray` (1.21.1, wheels for 3.15 and 3.15t) costs much less, and it sees memory of C libraries, which the note lists as the blind spot of `tracemalloc`. (b) In a process started by another one, `ru_maxrss` starts with the parent's peak on Linux. Anyone who compares "the peak memory of two versions" from a script that holds data gets the script's own number. It is in KiB on Linux and in bytes on macOS, and the note doesn't give the unit. (c) 73.5× holds only for a deep call stack.
- **Evidence:** (a) and (c) `memray_bench.py`, the note's 20,000 records, two runs: `tracemalloc` 8.5× and 8.3×. `memray` by default 1.0× and 1.0×, where it records requests to the system and not each small object. With `trace_python_allocators=True` 4.4× and 4.6×. `tracemalloc.start(25)` 16× and 16× from a shallow stack, 63× and 54× from 30 calls deep. (b) `maxrss.py`: the same child reports 12 MiB from a small parent and **612 MiB** from a parent that holds 600 MiB. `VmHWM` in `/proc/self/status` was 10.5 MiB both times.
- **Status:** confirmed. memray doesn't run on Windows.
- **Fix:** Name memray in the first paragraph, and as an alternative in the GUIDE.md row. Replace `ru_maxrss` with "`VmHWM` in `/proc/self/status`". Say that the cost of 25 frames depends on the depth of the stack.

## 18. Two smaller omissions

- **`profiling/sampling-profiler`, "raise the rate with `-r 10khz`", "within noise":** true only with a spare processor. With the program and the profiler on one CPU (`taskset -c 2`, as in a container limited to one), 10 kHz made the workload 1.8×, 1.6× and 2.0× slower, and 1 kHz 1.1× to 1.2×. Confirmed for 10 kHz. Add: "On a single CPU keep the default rate."
- **`functions/cache`, "A hit costs about as much as calling a trivial Python function":** the benchmark uses one `int` argument, which is its own key. `cache_args.py`: 22 and 27 ns for one `int`, 36 and 45 ns for two arguments (1.6×), **70 and 89 ns with one keyword** (3.2×). A related change in behavior is not mentioned: `scale(2.0, 3)` after `scale(2, 3)` returned `6`, not `6.0`, because equal arguments share an entry unless `typed=True`. Confirmed.

## No findings

- `functions/context-managers`: the class with `__init__` from the example was 4.2× and 3.9× faster than `@contextmanager` with an argument, and one reused instance saved another 1.6×, as the note says.

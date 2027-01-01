# Review of 14 notes in techniques/collections

CPython 3.15.3, default build unless "FT" is written. Times are medians of 3 to 15 rounds in which the variants took turns. Two numbers, such as "2.57 and 2.51", are two separate runs of the script; an FT number is one run. The machine was shared. Every script is in this folder and runs with `./run.sh <script>` (`WITH=sortedcontainers ./run.sh sortedlists.py`).

## 1. set-operations: `old.keys() - new.keys()` walks all of `new`, so it can be thousands of times slower than the comprehension

- **Where:** "`old.keys() - new.keys()` was 1.50× faster than the comprehension", the snippet `removed = old.keys() - new.keys()`, and the GUIDE.md row "Loop to compare two sets or dicts" (2.20×, 2.81× and 1.50×, "Unless: Order matters").
- **Problem:** The time depends on the size of `new`, not of `old`. Checking a small request, batch or configuration against a large table is the case that goes wrong. "Don't use it when" warns only about a short *list* and a large *set*.
- **Evidence:** `dictviews_sub` in `Objects/dictobject.c` copies `self` to a set and calls `difference_update(other)`. In `Objects/setobject.c`, `set_difference_update_internal` has a shortcut for a much larger `other`, but only if that is a real set. For a dict view it runs `while ((key = PyIter_Next(it)))` over all of it. From `views_sub.py`:

  | old / new | comprehension | `old.keys() - new.keys()` | |
  |---|---|---|---|
  | 10 / 100,000 keys | 0.31 µs | 1,366 µs | 4,352× and 3,834× slower (FT 4,139×) |
  | 100 / 10,000 keys | 2.37 µs | 144 µs | 61× and 61× slower (FT 67×) |
  | 10,000 / 10,000 strings, 1% removed | 369 µs | 383 µs | level (1.04× and 1.01× slower) |
  | 10,000 / 10,000, half removed, as in bench.py | | | 1.41× and 1.51× faster (`extra.py`) |

  So the 1.50× also needs about half of the keys to be missing.
- **Status:** confirmed.
- **Fix:** Add under "Don't use it when": "`old` is much smaller than `new`. `old.keys() - new.keys()` goes through all of `new`: with 10 and 100,000 keys it was about 4,000× slower than `{k for k in old if k not in new}`." Add the case to bench.py, and "`old` is much smaller than `new`" to the last column in GUIDE.md.

## 2. set-operations: `dict(new.items() - old.items())` is recommended, was never measured, and is about 1.9× slower than a comprehension

- **Where:** the snippet `changed = dict(new.items() - old.items())`, under the title "Let set operators do the loop".
- **Problem:** It builds a set of tuples from `new` and another tuple for each item of `old`, and hashes each tuple. The plain loop does none of that, works with values that can't be hashed, and keeps the order.
- **Evidence:** `views_sub.py`, 10,000 string keys, 1% of the values changed: `{k: v for k, v in new.items() if k not in old or old[k] != v}` 678 µs, `dict(new.items() - old.items())` 1,321 µs. 1.95× and 1.88× slower (FT 1.99×).
- **Status:** confirmed.
- **Fix:** Use the comprehension in the snippet, and say that `items()` with `-` is shorter but slower. Add both to bench.py.

## 3. aggregation: `min(prices) < 0` isn't a replacement for `any(...)`: it raises on an empty list and gives a wrong answer with NaN

- **Where:** the snippet `has_negative = min(prices) < 0  # one pass in C`, and the variant `min(xs) < 0` in the table. The only caveat given is an early match.
- **Problem:** The advice changes the behavior, and the note doesn't say so.
- **Evidence:** `aggregation.py`. Empty list: `any(...)` gives `False`, `min([])` raises `ValueError: min() iterable argument is empty`. `[nan, -1.0]`: `any(x < 0 ...)` gives `True`, `min(...) < 0` gives `False`.
- **Status:** confirmed.
- **Fix:** `has_negative = min(prices, default=0) < 0  # one pass in C; wrong if there can be a NaN`, and a line under "Don't use it when". Also say that `sum(xs)` over floats can differ from the loop in the last digits, because it has used compensated summation since 3.12: ten times 0.1 gives 1.0 with `sum` and 0.9999999999999999 with the loop. The benchmark can't show that, because all its values are multiples of 0.5.

## 4. compact-numbers: once the numbers have been sorted or shuffled, the array is the faster one, up to 5.9×

- **Where:** the title "…but don't loop over it", "The price is speed. … `sum()` over the array was 1.20× slower and a loop 1.23× slower", and the GUIDE.md row ("Unless: You loop over them in Python").
- **Problem:** The note is about millions of numbers, but measures 100,000 that lie in memory in the order in which they are read. That is the best case for a list. Once the list was sorted or shuffled, each read goes to a random place in memory. The repository's own memory-order note describes this effect.
- **Evidence:** `compact.py`, list against array:

  | | `sum()` | loop |
  |---|---|---|
  | 2,000,000 floats, sorted after they were made | array 5.37× and 5.88× faster (FT 3.40×) | array 1.92× and 1.81× faster (FT 1.29×) |
  | 2,000,000 floats, in the order they were made | array 1.38× and 1.40× faster (FT 1.20× slower) | array 1.26× and 1.22× slower |
  | 100,000 floats, sorted after they were made | array 2.49× and 2.31× faster (FT 1.31×) | no clear result |

- **Status:** confirmed for sorted data. The 1.4× in creation order is under the 1.5× limit: measure it with pyperf.
- **Fix:** Add a case with 2,000,000 floats, in order and sorted. Title: "Store millions of numbers in an `array`". Text: "For 100,000 floats read in the order they were made, a loop over the array was 1.23× slower. Once the list has been sorted or shuffled, the array wins, because its values lie next to each other: for two million floats `sum()` was more than 5× faster and a loop 1.8×." In creation order the loop stays about 1.2× slower at two million too.
- **Also (confirmed):** the saving of memory holds only if each number is its own object. Python 3.15 shares the integers up to 1024, so a list of a million small counts takes 8.4 MB and `array("q")` 8.0 MB. Only a smaller type code helps there: `array("h")` takes 2.0 MB (`extra.py`).

## 5. membership: "a set, at any size" is wrong for enum members, and for two or three strings that were just read

- **Where:** the title "Keep a set for membership tests, at any size", "The advice that a list wins for a handful of items doesn't hold here", and GUIDE.md under "Advice to drop": "The set won even with two".
- **Problem:** In bench.py the tested strings that are present are the very same objects as the items, and their hashes are known after the first run. So the set never computes a hash, and the list finds a match without comparing text. Strings from a file or a request have no hash yet. Enum members are a common handful of constants, and `Enum.__hash__` is a Python function (`Lib/enum.py`: `return hash(self._name_)`).
- **Evidence:** `membership.py` and `membership2.py`, 1,000 tests with half present:

  | | set against list |
  |---|---|
  | 2 enum members | 2.57× and 2.51× **slower** (FT 2.42×) |
  | 4 enum members | 2.02× and 1.94× **slower** (FT 1.96×) |
  | `x in {Color.RED, Color.BLUE}` against `x in (Color.RED, Color.BLUE)` | 4.90× and 4.71× **slower** (FT 4.83×) |
  | 2 new strings | 1.09× and 1.04× slower, so level (bench.py data: 1.49× faster) |
  | 3 new strings | level |
  | 5 new strings | 1.37× and 1.46× faster |
  | 10 new strings | 2.53× and 2.43× faster (bench.py data: 4.40× and 4.34×) |
  | 100 new strings | 17.6× and 17.5× faster |

- **Status:** confirmed.
- **Fix:** Add a case with enum members and one with strings that are split from a text inside the timed function. Title: "Keep a set for membership tests, from about five items". Add under "Don't use it when": "The items are a few enum members. Their hash runs Python code: `x in (Color.RED, Color.BLUE)` was 4.7× to 4.9× faster than the same with braces." Correct the rows in both GUIDE.md tables.
- **Also (confirmed):** "The compiler turns `x in {"a", "b"}` into a `frozenset` that is built once" holds only for literals. `x in {GET, HEAD}` or `{Color.RED, Color.BLUE}` compiles to `BUILD_SET`, which builds a new set for each test (`setliteral.py`). The note should say so, because a reader will use named constants there.

## 6. top-k: `heapq.nlargest` loses to sorting for short lists, and the 8.44× doesn't hold for the example with a `key`

- **Where:** "Use `heapq.nlargest` for a few items, and sort for many", "Switch to `sorted()` when you want more than about a tenth of the items", and GUIDE.md: "8.44× for 10 of 10,000 | You want more than a tenth of them".
- **Problem:** The rule depends on the length of the list as well as on the share, and only 10,000 plain numbers were measured. `nlargest` is a Python loop, so for short lists the C sort wins. The first line of the example uses `key=`, and then the gain is about half as large.
- **Evidence:** `topk.py`, `nlargest` against `sorted(..., reverse=True)[:k]`:

  | | plain numbers | `key=lambda order: order.total` |
  |---|---|---|
  | 10 of 10,000 | 8.62× and 8.56× faster | 5.03× and 4.00× faster (FT 4.92×) |
  | 10 of 1,000 | 3.19× and 2.97× faster | 1.97× and 1.95× faster, by the fastest rounds |
  | 100 of 1,000 | 1.28× and 1.24× slower | 1.16× and 1.19× slower |
  | 10 of 100 | 2.28× and 2.41× **slower** (FT 2.44×) | 1.89× and 1.78× **slower** |
  | 3 of 30 | 2.95× and 3.72× **slower** (FT 2.93×) | |

- **Status:** confirmed.
- **Fix:** Add the cases "10 of 100", "10 of 1,000" and "10 of 10,000 with a key". Text: "For a list of about a hundred items, sort. For a thousand, `nlargest` pays off when you want about 1% of them, and for 10,000 up to about a tenth." GUIDE.md: "8.44× for 10 of 10,000 numbers, about 4× to 5× with a `key` | The list has only hundreds of items, or you want more than a tenth".

## 7. sorted-lists: the package an expert would use, `sortedcontainers`, is missing

- **Where:** "The list has hundreds of thousands of items and changes all the time. `insort` finds the place quickly, but the insertion still moves everything after it." No alternative is named. GUIDE.md repeats `insort` at 30.6×.
- **Problem:** The reader with the hard case gets no answer, and the limit is set too high. `SortedList` was already ahead at 10,000 items, the size of the benchmark.
- **Evidence:** `sortedlists.py`, time to add one number:

  | Items | `insort` | `SortedList.add` | |
  |---|---|---|---|
  | 1,000 | 0.25 µs | 0.37 µs | insort 1.5× faster |
  | 10,000 | 0.93 µs | 0.42 µs | 2.19× and 2.33× |
  | 100,000 | 12.2 µs | 0.96 µs | 12.7× and 14.6× |
  | 1,000,000 | 256 µs | 4.08 µs | 63× and 51× |

  Searching is slower: `SortedList.bisect_left` took about 1.2× to 3× as long as `bisect_left`. Making the `SortedList` from an existing list isn't included in the times.
- **Status:** confirmed.
- **Fix:** Add a variant with `sortedcontainers` (a `# /// script` block) for 10,000 and 1,000,000 items. Text: "From about 10,000 items on, `SortedList` from the `sortedcontainers` package adds faster: 2.2× at 10,000 and more than 50× at a million." Change the limit in the last point to "tens of thousands".

## 8. generators: with millions of values the generator is faster, by about 1.5×

- **Where:** "Passing a generator expression where a list would do doesn't make code faster in any way that matters", the title "…to save memory, not time", and GUIDE.md under "Advice to drop".
- **Problem:** Only 100,000 values were measured. For a large input the list costs time too.
- **Evidence:** `generators.py` and `generators2.py`, `sum(x * 3 for …)` against `sum([x * 3 for …])`:

  | Values | Generator |
  |---|---|
  | 10 | 1.42× and 1.43× slower |
  | 1,000 | 1.10× and 1.12× slower |
  | 1,000,000 | 1.38× and 1.34× faster (floats: 1.57× and 1.46×) |
  | 5,000,000 | 1.62× and 1.53× faster |
  | 10,000,000 floats | 1.64× and 1.46× faster |

- **Status:** confirmed at 5,000,000. The cause was not examined.
- **Fix:** Add a case with 5,000,000 values, and write: "For 100,000 values the two were within 10%. With five million the generator was about 1.5× faster, and with ten it was 1.4× slower."

## 9. grouping: the gains depend on many records for each key, and `Counter` with a generator gains nothing

- **Where:** "`defaultdict(list)` was 1.48× faster", "`Counter(names)` was 1.54× faster than counting by hand, because its loop runs in C", the snippet `Counter(order.country for order in orders)  # count a computed key`, and both GUIDE.md rows.
- **Problem:** (a) There are 40 records for each key. With few records for each key `defaultdict` has to call `list` nearly every time. (b) The snippet passes a generator, and the gain is gone. (c) For a handful of items `Counter` is slower.
- **Evidence:** `grouping.py`:
  - Group 10,000 records: 250 keys 1.42× and 1.49× faster, 5,000 keys 1.00× and 1.03× slower, 10,000 keys 1.12× and 1.19× slower.
  - Count `order.country`: `Counter(o.country for o in orders)` 1.05× and 1.06× faster than the loop, `Counter([...])` 1.16× and 1.16×. In another test `Counter(map(itemgetter(0), pairs))` reached 1.29× and 1.29×.
  - `Counter(names)` with 5 names was 2.52× and 2.65× slower than the loop, with 20 names 1.15× and 1.18× slower, with 100 names 1.40× and 1.42× faster.
- **Status:** confirmed: (a) and (b) as gains that disappear, (c) as a slowdown.
- **Fix:** Add the cases "two records for each key" and "a computed key". Say: "With a generator, as in the third line, `Counter` is no faster than the loop. It is only shorter." Add to the GUIDE.md rows: "Unless: there are only a few records for each key", and "Unless: there are only a few dozen items, or you need a generator to get the key".

## 10. aggregation: the sentence about the JIT contradicts the table, and the best way to sum squares is missing

- **Where:** "The JIT widens the gap, because it speeds up the loop and not the generator", "The reason is that the built-in has to resume the generator for each item", and the case "sum of squares", where the loop comes out best.
- **Problem and evidence:**
  - In the note's own table the JIT *narrows* the gap for `any`, from 1.50× to 1.32×. The line with the generator itself got 1.37× faster (227 to 166 µs). The sentence is true only for `sum`.
  - For `any` the built-in isn't even called. The compiler replaces `any(<generator expression>)` with a loop in the caller: `maybe_optimize_function_call` in `Python/codegen.c`, for `all`, `any`, `tuple`, `list` and `set`. The generator is still resumed for each item, but by a `FOR_ITER` instruction (`aggregation.py` prints the bytecode).
  - `math.sumprod(xs, xs)` was 1.61× and 1.60× faster than the loop for the 10,000 floats of the benchmark, and 2.81× and 2.81× for integers. With the JIT it was level for floats (one run). The note on math functions has `sumprod`, but this one neither measures nor links it.
- **Status:** confirmed.
- **Fix:** "With the JIT the gap grew for `sum` (1.38× to 2.47×) and shrank for `any` (1.50× to 1.32×)." Cause: "The generator has to be resumed for each item." Add `math.sumprod(xs, xs)` as a variant, with a link to the math-functions note.

## 11. flatten: for a single pass over the items, two `for` loops beat `chain.from_iterable`

- **Where:** "You only loop over the items once. `chain.from_iterable(lists)` goes through them without building the list."
- **Problem:** The plain alternative is missing. It builds no list either, and it was the fastest form in every case. In most cases even building the flat list and looping over it beat `chain`.
- **Evidence:** `flatten.py`, adding up the items, against `chain.from_iterable`:

  | | two `for` loops | `for x in [*xs for xs in lists]` |
  |---|---|---|
  | 10,000 lists of 1 | 1.60× and 1.58× faster (FT 1.46×) | 1.20× and 1.16× faster (FT 1.48× slower) |
  | 1,000 lists of 3 | 1.45× and 1.42× faster (FT 1.57×) | 1.23× and 1.20× faster (FT level) |
  | 100 lists of 100 | 1.28× and 1.28× faster (FT 1.64×) | 1.18× and 1.21× faster (FT 1.37×) |

- **Status:** confirmed for lists of one item. For the others it is 1.3× to 1.45× on the default build.
- **Fix:** "You only loop over the items once. Write `for xs in lists: for x in xs:`. Use `chain.from_iterable(lists)` when another function needs one iterator."
- **Also (suspicion):** with lists of one item the gain of `[*xs for xs in lists]` was only 1.03× and 1.05×, and `extend`, which the note calls the best choice before 3.15, was 1.36× *slower* than the nested comprehension in both runs. Add this size.

## 12. batches-and-pairs: for the 1,000-row batches of the example, `batched` is 1.6× slower than slicing a list

- **Where:** "`batched(xs, 10)` was no faster than slicing a list by index", and GUIDE.md: "It is no faster than slicing a list". The snippet uses `batched(rows, 1000)`.
- **Problem:** Only batches of 10 were measured, where the two are level. A slice copies the pointers in one go, `batched` fetches the items one by one, so the loss shows with larger batches.
- **Evidence:** `batches.py`, a list of 100,000: batches of 10 1.08× and 1.09× slower, of 100 1.54× and 1.48×, of 1,000 1.64× and 1.61×. From a generator, `batched(gen, 1000)` was 1.27× and 1.25× faster than making a list first, so the advice for generators holds.
- **Status:** confirmed.
- **Fix:** Add a case with batches of 1,000. Text and GUIDE.md: "For a list it is level with slicing for batches of 10, and 1.6× slower for batches of 1,000."
- **Also (suspicion):** `list(map(operator.sub, xs[1:], xs))` was 1.43× and 1.42× faster than indexing, against 1.26× and 1.28× for `pairwise`. Add it as a variant.

## 13. queues: for a breadth-first search, a `for` loop over the growing list beats the `deque`

- **Where:** the snippet `while queue: job = queue.popleft(); queue.extend(job.children)` and "Items leave at the front: breadth-first search, …, work lists".
- **Problem:** If the items need not be freed while you go, nothing has to leave the front. A `for` loop over a list also visits the items that are appended during the loop.
- **Evidence:** `queues.py`, a tree of 10,000 nodes: `for job in queue: queue.extend(children[job])` was 1.54×, 1.34×, 1.55× and 1.54× faster than the `deque` in four runs (1.53× to 1.56× by the fastest rounds).
- **Status:** confirmed.
- **Fix:** Add under "Don't use it when": "You visit each item once and can keep them all in memory, as in most breadth-first searches. `for job in jobs: jobs.extend(job.children)` was about 1.5× faster: the loop also reaches the items added on the way." Keep the `deque` for sliding windows and long-running queues.

## 14. sort-keys: 2.45× is not what converting to one type gains

- **Where:** GUIDE.md: "Sort a mix of `int` and `float` | Convert to one type first | The mix was 2.45× slower", and the snippet `prices = sorted(float(price) for price in prices)`.
- **Problem:** The 2.45× compares the mix with a list of integers that needed no conversion. The advice was never measured. It also changes the result: all values come back as floats, and integers above 2**53 get rounded (`2**53 + 1` becomes `2**53`).
- **Evidence:** `sorting.py`, against `sorted(mixed)`: `sorted([float(x) for x in mixed])` 1.98× and 1.96× faster, `sorted(map(float, mixed))` 2.15× and 2.12×, `sorted(mixed, key=float)` 1.89× and 1.86×. The last one keeps the original values.
- **Status:** confirmed.
- **Fix:** Add `sorted(mixed, key=float)` and the conversion as variants, recommend `key=float`, and put their measured gain in GUIDE.md in place of 2.45×.
- **Also (suspicion):** "fast comparisons that work only when all keys have the same type" isn't the whole rule for integers. They must also be small (`ints_are_bounded` in `Objects/listobject.c`). Integers up to 10**12, such as timestamps in milliseconds, took 1.42× and 1.41× as long as integers up to 10**6.

## 15. frozendict: the 18.6× needs the very same object, not just an equal one

- **Where:** "If you keep the `frozendict`, its hash is computed only once and the lookup was 18.6× faster", and GUIDE.md: "2.06×, and 18.6× if you keep it".
- **Problem:** In bench.py the kept object is also the key in the dict, so nothing is compared. If each request or object keeps its own `frozendict`, the hash is cached, but all the items are compared on each lookup.
- **Evidence:** `fd.py`, ten items: the very key 20.2× and 20.0× faster than `tuple(sorted(d.items()))`, an equal `frozendict` with its hash already computed 4.80× and 5.04×.
- **Status:** confirmed, of minor weight.
- **Fix:** "…18.6× faster if it is the same object as the stored key, and about 5× if it is only equal to it." Add the variant.

## Notes without findings

- missing-keys. The results were the same with strings as keys, and with the lookup in a small function of its own. At 5% missing, `try` and `.get()` were already level in that function.

# Python performance playbook

Techniques for writing fast Python on CPython 3.15. Each one comes with a benchmark you can rerun on the default build, with the JIT on, and on the free-threaded build.

**Start with [GUIDE.md](GUIDE.md).** It has everything on one page: how to find the slow part, what to do instead and how much that helps, old advice that no longer holds, and the APIs worth knowing.

## Use it with a coding agent

Point the agent at the guide from the `AGENTS.md` or `CLAUDE.md` of your project:

```md
When you optimize Python code, profile first. Before you change a hot line, look it up in
https://raw.githubusercontent.com/chrisvaillancourt/python-performance-playbook/main/GUIDE.md
and read the note it links to, above all its section "Don't use it when". Measure the result.
```

Use the guide for looking things up, not as reading for every task. In [a test with twenty agents](case-studies/guide-test/README.md), those who had read all of it first didn't write faster programs than those without it.

## Case studies

[Does the guide help a coding agent?](case-studies/guide-test/README.md) Twenty agents, two programs, and no measurable difference.

[One program, step by step](case-studies/daily-report/README.md): what each tip from the guide did for a report over logs, CSV and JSON, which of them did nothing, and how far two coding agents got, one with the guide and one without.

## Techniques

<!-- table: Techniques -->

| Topic | Technique | Reach for it when |
|---|---|---|
| Profiling | [Sampling profiler](techniques/profiling/sampling-profiler/README.md) | Anything is slow and you don't know where the time goes |
| Profiling | [`tracemalloc`](techniques/profiling/tracemalloc/README.md) | Memory grows, or you want to compare peak memory |
| Startup | [Lazy imports](techniques/startup/lazy-imports/README.md) | A command or service imports modules that many runs never use |
| Startup | [Every import lazy](techniques/startup/lazy-imports-everywhere/README.md) | You want to know what lazy imports would save before you edit code |
| Startup | [`-X importtime`](techniques/startup/find-slow-imports/README.md) | A program starts slowly |
| Startup | [Compiled files and interpreter options](techniques/startup/interpreter-options/README.md) | You build a container image, or think of running with `-O`, `-S` or `-I` for speed |
| Interpreter | [Default, JIT or free-threaded](techniques/interpreter/choose-a-build/README.md) | You choose how to run a CPU-bound program |
| Interpreter | [The JIT on real programs](techniques/interpreter/jit-real-programs/README.md) | You think of running with `PYTHON_JIT=1` |
| Interpreter | [Why the JIT slows some programs down](techniques/interpreter/jit-slowdowns/README.md) | The JIT didn't help, or made things worse |
| Interpreter | [One type per loop](techniques/interpreter/one-type-per-loop/README.md) | A hot loop sees objects of several classes, or both `int` and `float` |
| Interpreter | [Pausing garbage collection](techniques/interpreter/pause-gc/README.md) | You load a large structure that stays in memory |
| Interpreter | [The standard library since 3.14](techniques/interpreter/stdlib-since-3.14/README.md) | You wonder what upgrading from 3.14 brings |
| Functions | [Function calls](techniques/functions/calls/README.md) | A tiny function is called millions of times |
| Functions | [Caching](techniques/functions/cache/README.md) | The same arguments come up again |
| Functions | [Dispatch](techniques/functions/dispatch/README.md) | You consider replacing `if`/`elif` with a dict or `match` |
| Functions | [Compiling one loop](techniques/functions/compile-one-loop/README.md) | One small loop is still too slow after everything else |
| Functions | [Checking types](techniques/functions/type-checks/README.md) | You use `isinstance` with a `Protocol`, or `singledispatch` |
| Functions | [Context managers](techniques/functions/context-managers/README.md) | A `with` statement runs in a hot loop |
| Objects | [Attributes and properties](techniques/objects/attribute-access/README.md) | A hot loop reads a `@property` |
| Objects | [Record types](techniques/objects/construction/README.md) | You create or keep many small records |
| Objects | [Enums](techniques/objects/enums/README.md) | Enum members or flags are used in a hot loop |
| Objects | [Records to dicts](techniques/objects/to-dict/README.md) | A profile shows `dataclasses.asdict` |
| Objects | [Copying](techniques/objects/copying/README.md) | A profile shows `copy.deepcopy` |
| Collections | [Membership tests](techniques/collections/membership/README.md) | You test `x in items` more than once |
| Collections | [Compound keys](techniques/collections/key-types/README.md) | A dict has keys of two or more parts |
| Collections | [Missing keys](techniques/collections/missing-keys/README.md) | You choose between `try`, `.get()` and `in` |
| Collections | [`frozendict`](techniques/collections/frozendict/README.md) | A mapping is part of a cache key, or shared by many callers |
| Collections | [Flattening](techniques/collections/flatten/README.md) | You join a list of lists |
| Collections | [Grouping and counting](techniques/collections/grouping/README.md) | You collect or count records by a key |
| Collections | [Sorting](techniques/collections/sort-keys/README.md) | You sort thousands of records |
| Collections | [The largest few](techniques/collections/top-k/README.md) | You sort only to take the first items |
| Collections | [Sorted lists](techniques/collections/sorted-lists/README.md) | You search a sorted list, or keep one sorted while adding to it |
| Collections | [Queues](techniques/collections/queues/README.md) | Items leave a list from the front |
| Collections | [Batches and pairs](techniques/collections/batches-and-pairs/README.md) | You process items in chunks, or compare neighbors |
| Collections | [Set operations](techniques/collections/set-operations/README.md) | You compare two collections |
| Collections | [Built-in aggregation](techniques/collections/aggregation/README.md) | You use `sum`, `min` or `any` over many items |
| Collections | [Generators](techniques/collections/generators/README.md) | You choose between a list and a generator expression |
| Collections | [Memory order](techniques/collections/memory-order/README.md) | You make an object for each of many rows to count or add them up |
| Collections | [Compact numbers](techniques/collections/compact-numbers/README.md) | Millions of numbers fill the memory |
| Strings | [Building strings](techniques/strings/build/README.md) | You put a long string together from pieces |
| Strings | [Formatting](techniques/strings/formatting/README.md) | You put values into text |
| Strings | [String methods before `re`](techniques/strings/methods-before-regex/README.md) | You search text for something fixed |
| Strings | [Replacing characters](techniques/strings/replace-characters/README.md) | You escape or delete characters |
| Strings | [Regex backtracking](techniques/strings/regex-backtracking/README.md) | A pattern hangs on some input |
| Bytes | [`bytearray.take_bytes()`](techniques/bytes/take-bytes/README.md) | You fill a `bytearray`, then hand its contents off as `bytes` |
| Bytes | [`memoryview` slices](techniques/bytes/memoryview-slices/README.md) | You cut large buffers into pieces |
| Bytes | [Text encodings](techniques/bytes/text-encodings/README.md) | You encode a lot of data as base64, base85 or hex |
| Bytes | [Binary records](techniques/bytes/binary-records/README.md) | You decode fixed-size records |
| Numbers | [`math` functions](techniques/numbers/math-functions/README.md) | You write a dot product, a distance or bit counting by hand |
| Numbers | [Money](techniques/numbers/decimal/README.md) | You think that `Decimal` is too slow |
| Numbers | [Statistics](techniques/numbers/statistics/README.md) | You use `statistics.mean` or `stdev` |
| Numbers | [NumPy](techniques/numbers/numpy/README.md) | You calculate with more than about a hundred numbers |
| Concurrency | [Free-threaded scaling](techniques/concurrency/free-threaded-scaling/README.md) | CPU-bound Python work splits into parts |
| Concurrency | [Shared state](techniques/concurrency/shared-state/README.md) | Threads are slower than one thread |
| Concurrency | [Sharing objects](techniques/concurrency/sharing-objects/README.md) | Threads read the same data, and four are slower than one |
| Concurrency | [Worker pools](techniques/concurrency/worker-pools/README.md) | You choose between threads, interpreters and processes |
| Concurrency | [Starting workers](techniques/concurrency/start-workers/README.md) | A short program starts processes or interpreters |
| Concurrency | [Large arguments](techniques/concurrency/large-arguments/README.md) | Workers receive megabytes of data |
| Concurrency | [Eager tasks](techniques/concurrency/eager-tasks/README.md) | Many asyncio tasks finish without waiting |
| Concurrency | [uvloop](techniques/concurrency/uvloop/README.md) | An `asyncio` server handles many small messages |
| Concurrency | [`SimpleQueue`](techniques/concurrency/simple-queue/README.md) | Threads pass many items to each other |
| Concurrency | [Shared iterators](techniques/concurrency/shared-iterators/README.md) | Threads take work from one generator |
| Concurrency | [Child process timeouts](techniques/concurrency/subprocess-wait/README.md) | You run many short commands with a timeout |
| Files and data | [Reading lines](techniques/io/read-lines/README.md) | You go through a large text file |
| Files and data | [Searching a large file](techniques/io/search-large-file/README.md) | You look for a few strings in a file of hundreds of megabytes |
| Files and data | [Writing lines](techniques/io/write-lines/README.md) | You write many short lines |
| Files and data | [Listing directories](techniques/io/directories/README.md) | You go through folders with many files |
| Files and data | [Path strings](techniques/io/path-strings/README.md) | You build thousands of paths |
| Files and data | [Writing JSON](techniques/io/json-dump/README.md) | You use `json.dump`, or `json.dumps` with options in a loop |
| Files and data | [orjson and msgspec](techniques/io/json-encoders/README.md) | A profile shows a lot of time in `json` |
| Files and data | [Zstandard](techniques/io/zstandard/README.md) | You compress with gzip and control both ends |
| Files and data | [Zstandard dictionaries](techniques/io/zstd-dictionaries/README.md) | You compress many small messages, each by itself |
| Files and data | [Pickling large buffers](techniques/io/pickle-buffers/README.md) | You store or send large arrays with pickle |
| Files and data | [SQLite inserts](techniques/io/sqlite-inserts/README.md) | You write many rows |
| Files and data | [SQLite's write-ahead log](techniques/io/sqlite-wal/README.md) | You commit many small transactions |
| Files and data | [CSV rows](techniques/io/csv-rows/README.md) | You read large CSV files |
| Files and data | [Timestamps](techniques/io/timestamps/README.md) | You parse or write many dates |
| Files and data | [Disabled logging](techniques/io/disabled-logging/README.md) | Debug messages sit in busy code |
| Old advice | [Hoisted methods](techniques/old-advice/hoisted-methods/README.md) | You see `append = items.append` before a loop |
| Old advice | [Local copies of globals](techniques/old-advice/local-copies/README.md) | You see `_len = len` at the top of a function |
| Old advice | [`append` loops](techniques/old-advice/append-loops/README.md) | You consider turning loops into comprehensions |
| Old advice | [Small idioms](techniques/old-advice/small-idioms/README.md) | You wonder about `{}` against `dict()` and the like |

<!-- end -->

What to cover next is in [BACKLOG.md](BACKLOG.md).

## Run a benchmark

```sh
uv python install 3.15 3.15t 3.14   # 3.14 only for the notes that compare with it
uv run scripts/bench.py techniques/bytes/take-bytes                   # all three builds, a few minutes
uv run scripts/bench.py techniques/bytes/take-bytes --min-time 0.05   # shorter timings, for many cases
uv run scripts/bench.py techniques/bytes/take-bytes --fast            # rough numbers while iterating
uv run scripts/bench.py techniques/bytes/* --write --skip-done        # a batch, with the tables written into the notes
uv run scripts/bench.py techniques/bytes/take-bytes --history         # the ratios of all runs so far
```

Numbers depend on the machine. Compare variants within one table, never times across tables.

## Work on it in a Claude Code cloud session

1. In the [environment settings](https://code.claude.com/docs/en/cloud-environments#allow-specific-domains), keep network access at **Limited** with **Allow package managers** checked, and add these allowed domains:

   ```text
   releases.astral.sh
   docs.python.org
   peps.python.org
   numpy.org
   sqlite.org
   docs.cython.org
   mypyc.readthedocs.io
   numba.readthedocs.io
   cffi.readthedocs.io
   pyperf.readthedocs.io
   ```

   uv downloads Python 3.15 from the first one. The others hold the documentation that the notes link to. None of them is on the default list.
2. Make sure the [Claude GitHub App](https://github.com/apps/claude) can access this repository.
3. Start a session at [claude.ai/code](https://claude.ai/code), or from this folder:

   ```sh
   claude --cloud "Take the first three unchecked items in BACKLOG.md and open a PR."
   ```

When a session starts, [scripts/cloud-session-start.sh](scripts/cloud-session-start.sh) installs both 3.15 builds and the project's tools, then tells Claude about anything that failed. [AGENTS.md](AGENTS.md) holds the rules Claude follows.

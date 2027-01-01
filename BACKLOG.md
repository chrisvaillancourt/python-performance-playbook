# Backlog

Claims to test. They come from the 3.15 release notes and from earlier measurements on an Apple silicon Mac, so treat each as a lead until it has a benchmark here. Check an item off when its note lands, including when the claim turned out false.

## New in 3.15

- [x] `lazy import` cuts the startup of commands that don't use every import
- [x] `bytearray.take_bytes()` avoids the copy in `bytes(buffer)`
- [x] The JIT (`PYTHON_JIT=1`) helps float-heavy and attribute-heavy loops. The claim that it does little for integer loops was false
- [x] `[*xs for xs in lists]` against a nested comprehension and `itertools.chain.from_iterable`
- [x] `frozendict` against `dict` and `MappingProxyType`: build, lookup, hash, use as a cache key
- [x] base64 is 2–3× faster, and base32 and base85 about 100× faster, than in 3.14 (needs a 3.14 baseline)
- [x] `-X lazy_imports=all` on a real command-line tool: what it saves and what it breaks
- [x] `Popen.wait(timeout=...)` no longer polls: latency and CPU time

## Find the slow part first

- [x] Profile with `profiling.sampling`: flame graph, attaching to a live process, `--mode gil`
- [x] When to use `profiling.tracing` instead, and why never to benchmark under it
- [x] Find slow imports with `-X importtime`
- [x] Find allocations with `tracemalloc`

## Work with the interpreter

- [x] Keep hot call sites to one type, so specialized bytecode stays specialized
- [x] Plain attributes and `__slots__` against `@property`
- [x] Object construction: class, slotted dataclass, named tuple, tuple
- [x] `try`/`except KeyError` against `.get()` at different miss rates
- [x] `gc.disable()` or `gc.freeze()` around bulk construction

## Data structures and algorithms

- [x] Set and dict membership against lists: where the crossover is
- [x] `deque`, `heapq` (including the `_max` functions from 3.14) and `bisect` against sorting and scanning
- [x] `math.sumprod` and `sum` against hand-written loops
- [x] `functools.cache`: how much work makes a hit worth it

## Threads and concurrency

- [x] Free-threaded CPU scaling with per-thread state, up to 4 threads
- [x] One shared object read by many threads destroys that scaling. Which objects, and how to avoid it, is in the note on sharing objects
- [x] Threads, `InterpreterPoolExecutor` and processes for CPU work: the task size where each wins
- [x] `asyncio.eager_task_factory` for many short tasks
- [x] `queue.SimpleQueue` against `queue.Queue`

## Files and serialization

- [x] `compression.zstd` against gzip: speed and size by level
- [x] `os.scandir` against `Path.iterdir` and `os.listdir`
- [x] Pickle protocol 5 with out-of-band buffers
- [x] `memoryview` slices: the size where they start to pay off
- [x] `sqlite3` `executemany` in one transaction

## Old advice to retest

- [x] Hoisting bound methods (`append = items.append`) no longer helps
- [x] `"".join` against `+=` in a loop
- [x] Comprehensions against `append` loops
- [x] Copying globals into locals

## Leads from the first round

- [x] CPU time of `Popen.wait(timeout=...)` on 3.14 and 3.15
- [ ] Thread scaling past four threads, on a machine with enough cores
- [x] The JIT on real programs, and how long they must run before it pays off. About as many got slower as faster, and the slow ones get worse with time
- [x] Cython, mypyc, Numba and C for one small loop
- [x] Starting workers with `fork`, `forkserver`, `spawn` and interpreters
- [x] asyncio against uvloop on 3.15, on both builds
- [ ] uvloop with TLS, larger messages and a real network
- [ ] The same tables on Apple silicon, where the release notes report larger JIT gains. `scripts/bench.py` runs there too, and the results stay apart from those of the cloud
- [x] `PRAGMA journal_mode=WAL` for many small SQLite commits
- [x] A Zstandard dictionary for small, similar messages
- [x] `mmap` for a few searches in a very large file
- [x] Third-party JSON encoders against `json.dumps`
- [x] Hidden costs in the standard library: runtime protocols, `singledispatch`, enums, `asdict`, `Decimal`, `statistics` and compound dict keys

## Leads from the second round

- [ ] The signs for and against the JIT, tested on programs that weren't used to find them
- [ ] Why reading and writing `d[key]` gets slower with the JIT
- [ ] mypyc on a whole module of typed functions and classes, which is what it is made for
- [ ] What SQLite loses in a real power failure, with `synchronous=NORMAL` and on a disk that is mounted with barriers
- [ ] orjson and Numba on the free-threaded build, once they have wheels for it
- [ ] Zstandard dictionaries on messages from a real service
- [x] Several agents with and without the guide on several programs. Twenty agents and two programs showed no measurable difference

## Leads from the reviews of January 2027

- [ ] The noisiest tables on a quiet machine: the calls since 3.14, text encodings, aggregation, `frozendict` and enums
- [ ] Threads and processes on four real cores. On the shared virtual CPUs, the same test gained between 2 and 3.4×

## Leads from the test with twenty agents

Measured by the agents in single programs, so they need a benchmark:

- [ ] Let the serial part of a program start while other processes still parse. In one of the two programs, the seven fastest of ten did that
- [ ] `marshal` in place of `pickle` for results of plain tuples, lists and numbers. Calling `marshal.load` on a pipe was slow, and sending the length first and then `marshal.loads` was fast
- [ ] Floats or integers in place of `datetime` and `timedelta` in a hot simulation, and floats against integers above 2**30
- [ ] Lines that the sampling profiler blames wrongly, such as one that only calls a function
- [ ] The guide with tasks where a model's knowledge is likely to fail: new features, threads that share data, wrong common advice, programs too large to rewrite, and smaller models

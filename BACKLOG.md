# Backlog

Claims to test. They come from the 3.15 release notes and from earlier measurements on an Apple silicon Mac, so treat each as a lead until it has a benchmark here. Check an item off when its note lands, including when the claim turned out false.

## New in 3.15

- [x] `lazy import` cuts the startup of commands that don't use every import
- [x] `bytearray.take_bytes()` avoids the copy in `bytes(buffer)`
- [ ] The JIT (`PYTHON_JIT=1`) helps float-heavy and attribute-heavy loops, and does little for integer loops
- [ ] `[*xs for xs in lists]` against a nested comprehension and `itertools.chain.from_iterable`
- [ ] `frozendict` against `dict` and `MappingProxyType`: build, lookup, hash, use as a cache key
- [ ] base64 is 2–3× faster, and base32 and base85 about 100× faster, than in 3.14 (needs a 3.14 baseline)
- [ ] `-X lazy_imports=all` on a real command-line tool: what it saves and what it breaks
- [ ] `Popen.wait(timeout=...)` no longer polls: latency and CPU time

## Find the slow part first

- [ ] Profile with `profiling.sampling`: flame graph, attaching to a live process, `--mode gil`
- [ ] When to use `profiling.tracing` instead, and why never to benchmark under it
- [ ] Find slow imports with `-X importtime`
- [ ] Find allocations with `tracemalloc`

## Work with the interpreter

- [ ] Keep hot call sites to one type, so specialized bytecode stays specialized
- [ ] Plain attributes and `__slots__` against `@property`
- [ ] Object construction: class, slotted dataclass, named tuple, tuple
- [ ] `try`/`except KeyError` against `.get()` at different miss rates
- [ ] `gc.disable()` or `gc.freeze()` around bulk construction

## Data structures and algorithms

- [ ] Set and dict membership against lists: where the crossover is
- [ ] `deque`, `heapq` (including the `_max` functions from 3.14) and `bisect` against sorting and scanning
- [ ] `math.sumprod` and `sum` against hand-written loops
- [ ] `functools.cache`: how much work makes a hit worth it

## Threads and concurrency

- [ ] Free-threaded CPU scaling with per-thread state, up to 4 threads
- [ ] One shared object read by many threads destroys that scaling
- [ ] Threads, `InterpreterPoolExecutor` and processes for CPU work: the task size where each wins
- [ ] `asyncio.eager_task_factory` for many short tasks
- [ ] `queue.SimpleQueue` against `queue.Queue`

## Files and serialization

- [ ] `compression.zstd` against gzip: speed and size by level
- [ ] `os.scandir` against `Path.iterdir` and `os.listdir`
- [ ] Pickle protocol 5 with out-of-band buffers
- [ ] `memoryview` slices: the size where they start to pay off
- [ ] `sqlite3` `executemany` in one transaction

## Old advice to retest

- [ ] Hoisting bound methods (`append = items.append`) no longer helps
- [ ] `"".join` against `+=` in a loop
- [ ] Comprehensions against `append` loops
- [ ] Copying globals into locals

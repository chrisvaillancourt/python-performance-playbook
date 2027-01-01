# Cache functions that do more than a few steps of work

A hit in `functools.cache` costs about as much as calling a trivial Python function. Caching a ten-step loop made repeated calls @@ratio: ten-step loop, all hits, @cache@@ faster. Caching `x * x + 1` gained nothing (@@time: x * x + 1, no cache@@ without the cache, @@time: x * x + 1, @cache@@ with it), and when every argument was new, the cache only added cost (@@ratio: all misses, @cache@@ slower).

These hits had one integer as the argument. With two arguments a hit took @@ratio: a hit, two arguments@@ as long, and with a keyword @@ratio: a hit, one argument and a keyword@@.

```python
from functools import cache, lru_cache


@cache  # the set of arguments is small and fixed
def rate(currency): ...


@lru_cache(maxsize=10_000)  # the arguments come from users or data
def geocode(address): ...
```

`@cache` never forgets, so with unlimited arguments it is a memory leak. `lru_cache` cost about the same for hits here. `function.cache_info()` reports hits and misses.

## Use it when

- The function always returns the same result for the same arguments, and calls repeat.
- One call takes more than about 100 ns. The more it takes, the lower the hit rate you can accept.

## Don't use it when

- Arguments rarely repeat.
- Threads share it on the free-threaded build, and a call takes less than a few microseconds. Every hit updates one counter. In four threads, one cache for all was @@free-threaded, four threads, one @cache for all threads, against no cache@@, and one for each thread @@the same, a @cache for each thread@@. For that, write `rate = cache(load_rate)` in the function that the thread runs.
- Arguments aren't hashable. Converting a dict to a key on each call costs more than a cheap function. See [`frozendict`](../../collections/frozendict/README.md) for the least expensive key.
- The result depends on the type. After `scale(2, 3)`, a cached `scale(2.0, 3)` returns `6`, not `6.0`, unless you use `lru_cache(typed=True)`.
- The result is mutable and callers change it. They all share one object.
- It decorates a method. The cache then keeps every `self` alive. Cache a module-level function instead, or use `cached_property`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 16 of 39 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| `x * x + 1`, all hits | `no cache` | 45 µs ±27%, baseline | 29.9 µs ±16%, baseline | 40.3 µs ±13%, baseline |
| `x * x + 1`, all hits | `@cache` | 41.7 µs ±20%, within noise | 35.4 µs ±6%, within noise | 41.9 µs ±0%, within noise |
| ten-step loop, all hits | `no cache` | 224 µs ±19%, baseline | 171 µs ±32%, baseline | 199 µs ±1%, baseline |
| ten-step loop, all hits | `@cache` | 44.6 µs ±22%, 5.03× faster | 34.8 µs ±0%, 4.92× faster | 42.5 µs ±4%, 4.69× faster |
| ten-step loop, all hits | `@lru_cache(maxsize=128)` | 48.6 µs ±25%, 4.61× faster | 35.9 µs ±0%, 4.78× faster | 50.8 µs ±0%, 3.92× faster |
| ten-step loop, all misses | `no cache` | 265 µs ±27%, baseline | 162 µs ±1%, baseline | 246 µs ±1%, baseline |
| ten-step loop, all misses | `@cache` | 268 µs ±2%, within noise | 217 µs ±1%, 1.34× slower | 374 µs ±32%, 1.52× slower |
| a hit, by its arguments | `one integer` | 38.6 µs ±3%, baseline | 38.7 µs ±22%, baseline | 45.5 µs ±25%, baseline |
| a hit, by its arguments | `two arguments` | 54.9 µs ±11%, 1.42× slower | 50.3 µs ±14%, within noise | 58 µs ±2%, 1.27× slower |
| a hit, by its arguments | `one argument and a keyword` | 95.4 µs ±4%, 2.47× slower | 90.2 µs ±13%, 2.33× slower | 96.8 µs ±3%, 2.13× slower |
| ten-step loop, hits in four threads | `no cache` | 16.6 ms ±3%, baseline | 12.8 ms ±4%, baseline | 4.69 ms ±5%, baseline |
| ten-step loop, hits in four threads | `one @cache for all threads` | 3.83 ms ±3%, 4.34× faster | 3.53 ms ±5%, 3.63× faster | 15.9 ms ±12%, 3.39× slower |
| ten-step loop, hits in four threads | `a @cache for each thread` | 4.03 ms ±6%, 4.13× faster | 3.3 ms ±2%, 3.88× faster | 1.41 ms ±3%, 3.32× faster |

Each run makes 1,000 calls, or 20,000 in each of four threads. "All hits" repeats ten arguments. "All misses" empties the cache and then uses each argument once.

## Sources

- [`functools.cache`](https://docs.python.org/3.15/library/functools.html#functools.cache) and [`functools.lru_cache`](https://docs.python.org/3.15/library/functools.html#functools.lru_cache)
- The shared counter, `self->hits`, in [`_functoolsmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/_functoolsmodule.c)

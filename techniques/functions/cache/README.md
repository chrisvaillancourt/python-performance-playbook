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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| `x * x + 1`, all hits | `no cache` | 34.7 µs ±1%, baseline | 27.2 µs ±1%, baseline | 36.9 µs ±3%, baseline |
| `x * x + 1`, all hits | `@cache` | 36.1 µs ±0%, 1.04× slower | 33.6 µs ±11%, 1.24× slower | 40 µs ±2%, 1.08× slower |
| ten-step loop, all hits | `no cache` | 180 µs ±1%, baseline | 138 µs ±2%, baseline | 188 µs ±1%, baseline |
| ten-step loop, all hits | `@cache` | 36.3 µs ±1%, 4.94× faster | 33.2 µs ±1%, 4.16× faster | 40 µs ±1%, 4.70× faster |
| ten-step loop, all hits | `@lru_cache(maxsize=128)` | 37.8 µs ±1%, 4.75× faster | 33.7 µs ±1%, 4.10× faster | 48 µs ±1%, 3.92× faster |
| ten-step loop, all misses | `no cache` | 205 µs ±1%, baseline | 158 µs ±9%, baseline | 232 µs ±1%, baseline |
| ten-step loop, all misses | `@cache` | 248 µs ±1%, 1.21× slower | 203 µs ±0%, 1.29× slower | 283 µs ±1%, 1.22× slower |
| ten-step loop, all misses | `@lru_cache(maxsize=128)` | 253 µs ±2%, 1.23× slower | 212 µs ±1%, 1.34× slower | 297 µs ±3%, 1.28× slower |

Each run makes 1,000 calls, or 20,000 in each of four threads. "All hits" repeats ten arguments. "All misses" empties the cache and then uses each argument once.

## Sources

- [`functools.cache`](https://docs.python.org/3.15/library/functools.html#functools.cache) and [`functools.lru_cache`](https://docs.python.org/3.15/library/functools.html#functools.lru_cache)
- The shared counter, `self->hits`, in [`_functoolsmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/_functoolsmodule.c)

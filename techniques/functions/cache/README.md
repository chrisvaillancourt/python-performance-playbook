# Cache functions that do more than a few steps of work

A hit in `functools.cache` costs about as much as calling a trivial Python function. Caching a ten-step loop made repeated calls 4.94× faster. Caching `x * x + 1` gained nothing on any build, and with the JIT it was 1.20× slower. When every argument was new, the cache only added cost: the calls took 1.2 to 1.5× as long in most runs.

These hits had one integer as the argument. With two arguments a hit took 1.4 to 1.5× as long, and with a keyword 2.41×.

```python
from functools import cache, lru_cache


@cache  # the set of arguments is small and fixed
def rate(currency): ...


@lru_cache(maxsize=10_000)  # the arguments come from users or data
def geocode(address): ...
```

`@cache` never forgets, so with unlimited arguments it is a memory leak. `lru_cache` cost about the same for hits on the default build. `function.cache_info()` reports hits and misses.

## Use it when

- The function always returns the same result for the same arguments, and calls repeat.
- One call takes more than about 100 ns. The more it takes, the lower the hit rate you can accept.

## Don't use it when

- Arguments rarely repeat.
- Threads share it on the free-threaded build, and a call takes less than a few microseconds. Every hit changes a counter that they share. With four threads and the ten-step loop, one cache for all was 3.4 to 3.9× slower than no cache, and one for each thread 3.33× faster. For that, write `rate = cache(load_rate)` in the function that the thread runs. In a thread pool that function runs once for each task, and would start with an empty cache every time. So create the cache in the pool's `initializer=` there, and keep it in a `threading.local()`.
- Arguments aren't hashable. Converting a dict to a key on each call costs more than a cheap function. See [`frozendict`](../../collections/frozendict/README.md) for the least expensive key.
- The result depends on the type. After `scale(2, 3)`, a cached `scale(2.0, 3)` returns `6`, not `6.0`, unless you use `lru_cache(typed=True)`.
- The result is mutable and callers change it. They all share one object.
- It decorates a method. The cache then keeps every `self` alive. Cache a module-level function instead, or use `cached_property`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 39 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| `x * x + 1`, all hits | `no cache` | 36.8 µs ±1%, baseline | 29 µs ±2%, baseline | 38.9 µs ±2%, baseline |
| `x * x + 1`, all hits | `@cache` | 48.7 µs ±33%, within noise | 34.7 µs ±1%, 1.20× slower | 41.9 µs ±1%, 1.08× slower |
| ten-step loop, all hits | `no cache` | 190 µs ±1%, baseline | 145 µs ±1%, baseline | 197 µs ±1%, baseline |
| ten-step loop, all hits | `@cache` | 38.6 µs ±1%, 4.94× faster | 35.2 µs ±11%, 4.11× faster | 40.8 µs ±1%, 4.83× faster |
| ten-step loop, all hits | `@lru_cache(maxsize=128)` | 39.9 µs ±1%, 4.77× faster | 35.8 µs ±1%, 4.03× faster | 50.3 µs ±2%, 3.92× faster |
| ten-step loop, all misses | `no cache` | 217 µs ±1%, baseline | 161 µs ±2%, baseline | 244 µs ±1%, baseline |
| ten-step loop, all misses | `@cache` | 262 µs ±1%, 1.21× slower | 214 µs ±1%, 1.33× slower | 297 µs ±1%, 1.22× slower |
| a hit, by its arguments | `one integer` | 38.7 µs ±6%, baseline | 34.2 µs ±1%, baseline | 41.4 µs ±2%, baseline |
| a hit, by its arguments | `two arguments` | 59.3 µs ±34%, within noise | 48.3 µs ±1%, 1.41× slower | 56.5 µs ±1%, 1.37× slower |
| a hit, by its arguments | `one argument and a keyword` | 93.2 µs ±2%, 2.41× slower | 88.1 µs ±4%, 2.57× slower | 95.7 µs ±3%, 2.31× slower |
| ten-step loop, hits in four threads | `no cache` | 16.1 ms ±3%, baseline | 12.4 ms ±2%, baseline | 4.57 ms ±2%, baseline |
| ten-step loop, hits in four threads | `one @cache for all threads` | 3.62 ms ±3%, 4.46× faster | 3.56 ms ±6%, 3.49× faster | 17.8 ms ±5%, 3.89× slower |
| ten-step loop, hits in four threads | `a @cache for each thread` | 3.56 ms ±2%, 4.52× faster | 3.64 ms ±11%, 3.42× faster | 1.37 ms ±2%, 3.33× faster |

Each run makes 1,000 calls, or 20,000 in each of four threads. "All hits" repeats ten arguments. "All misses" empties the cache and then uses each argument once.

## Sources

- [`functools.cache`](https://docs.python.org/3.15/library/functools.html#functools.cache) and [`functools.lru_cache`](https://docs.python.org/3.15/library/functools.html#functools.lru_cache)
- The shared counter, `self->hits`, in [`_functoolsmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/_functoolsmodule.c)

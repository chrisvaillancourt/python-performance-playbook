# Use `frozendict` for cache keys, shared settings and cheap copies

`frozendict` is a new built-in in Python 3.15: a dict that can't change and can be hashed. As a cache key made from a dict it was @@ratio: look up a cached result / frozendict(d)@@ faster than the usual `tuple(sorted(d.items()))`.

If you keep the `frozendict`, its hash is computed only once. The lookup was then @@ratio: look up a cached result / a frozendict you kept, the same object@@ faster with the very object that is stored as the key. With another object that is equal to it, it was @@ratio: look up a cached result / a frozendict you kept, equal to the key@@, because Python compares all the items.

Copying one costs only the call, because the copy is the same object. That was @@ratio: defensive copy / frozendict(fd)@@ faster than `dict(d)` for ten items, and the gap grows with the size.

```python
DEFAULTS = frozendict(timeout=30, retries=3)


def connect(options=DEFAULTS):  # a safe default argument
    settings = options | {"retries": 5}  # a new frozendict; DEFAULTS is unchanged


@functools.cache
def plan(options: frozendict): ...  # works as a cache key
```

## Use it when

- A mapping is part of a cache key.
- Many callers or threads share one mapping, and you now copy it to be safe.
- You wrap a dict in `MappingProxyType` to protect it. Reads through the proxy took @@ratio: 1,000 reads / MappingProxyType@@ as long as reads from a dict. Reads from a `frozendict` cost about the same as from a dict.

## Don't use it when

- The mapping changes often. `|` copies all of it each time.
- The values can't be hashed and you need a key. `hash()` raises `TypeError` then, just as for a tuple.
- A library checks `isinstance(x, dict)`. `frozendict` isn't a subclass of `dict`. Check against `collections.abc.Mapping` in your own code.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| look up a cached result | `tuple(sorted(d.items()))` | 502 ns ±1%, baseline | 482 ns ±1%, baseline | 541 ns ±2%, baseline |
| look up a cached result | `frozenset(d.items())` | 451 ns ±3%, 1.11× faster | 442 ns ±2%, 1.09× faster | 462 ns ±2%, 1.17× faster |
| look up a cached result | `frozendict(d)` | 243 ns ±4%, 2.06× faster | 235 ns ±4%, 2.05× faster | 241 ns ±2%, 2.24× faster |
| look up a cached result | `a frozendict you kept` | 27 ns ±2%, 18.61× faster | 21.7 ns ±2%, 22.26× faster | 28 ns ±1%, 19.28× faster |
| 1,000 reads | `dict` | 18.1 µs ±5%, baseline | 22.3 µs ±5%, baseline | 22.7 µs ±9%, baseline |
| 1,000 reads | `MappingProxyType` | 20.7 µs ±5%, 1.14× slower | 16 µs ±4%, 1.39× faster | 24.4 µs ±4%, within noise |
| 1,000 reads | `frozendict` | 19.1 µs ±9%, within noise | 22.3 µs ±8%, within noise | 22.6 µs ±7%, within noise |
| defensive copy | `dict(d)` | 75.2 ns ±2%, baseline | 69.8 ns ±1%, baseline | 97.2 ns ±3%, baseline |
| defensive copy | `frozendict(fd)` | 32.6 ns ±1%, 2.31× faster | 27.7 ns ±1%, 2.52× faster | 34.5 ns ±1%, 2.82× faster |

The mapping has ten items.

## Sources

- [PEP 814, Add frozendict built-in type](https://peps.python.org/pep-0814/)
- [`frozendict`](https://docs.python.org/3.15/builtins/stdtypes.html#frozendict)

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 18 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| look up a cached result | `tuple(sorted(d.items()))` | 542 ns ±6%, baseline | 717 ns ±25%, baseline | 597 ns ±9%, baseline |
| look up a cached result | `frozenset(d.items())` | 503 ns ±9%, within noise | 486 ns ±9%, 1.48× faster | 489 ns ±3%, 1.22× faster |
| look up a cached result | `frozendict(d)` | 266 ns ±8%, 2.04× faster | 258 ns ±8%, 2.78× faster | 264 ns ±9%, 2.26× faster |
| look up a cached result | `a frozendict you kept, equal to the key` | 116 ns ±18%, 4.67× faster | 108 ns ±10%, 6.61× faster | 135 ns ±24%, 4.42× faster |
| look up a cached result | `a frozendict you kept, the same object` | 28.4 ns ±2%, 19.13× faster | 23.7 ns ±14%, 30.22× faster | 31.8 ns ±21%, 18.79× faster |
| 1,000 reads | `dict` | 19.5 µs ±7%, baseline | 25.9 µs ±20%, baseline | 24.8 µs ±11%, baseline |
| 1,000 reads | `MappingProxyType` | 23.3 µs ±11%, within noise | 22.2 µs ±37%, within noise | 28.8 µs ±18%, within noise |
| 1,000 reads | `frozendict` | 21.7 µs ±23%, within noise | 27.3 µs ±16%, within noise | 26.6 µs ±18%, within noise |
| defensive copy | `dict(d)` | 100 ns ±26%, baseline | 77.1 ns ±7%, baseline | 115 ns ±17%, baseline |
| defensive copy | `frozendict(fd)` | 51.7 ns ±27%, 1.94× faster | 36.6 ns ±24%, 2.11× faster | 49.8 ns ±34%, 2.30× faster |

The mapping has ten items.

## Sources

- [PEP 814, Add frozendict built-in type](https://peps.python.org/pep-0814/)
- [`frozendict`](https://docs.python.org/3.15/builtins/stdtypes.html#frozendict)

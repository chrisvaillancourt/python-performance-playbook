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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 21 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| look up a cached result | `tuple(sorted(d.items()))` | 623 ns ±24%, baseline | 610 ns ±21%, baseline | 570 ns ±2%, baseline |
| look up a cached result | `frozenset(d.items())` | 490 ns ±6%, within noise | 521 ns ±18%, within noise | 511 ns ±15%, within noise |
| look up a cached result | `frozendict(d)` | 259 ns ±4%, 2.41× faster | 301 ns ±24%, 2.02× faster | 273 ns ±19%, 2.09× faster |
| look up a cached result | `a frozendict you kept, equal to the key` | 129 ns ±25%, 4.83× faster | 115 ns ±13%, 5.29× faster | 115 ns ±8%, 4.95× faster |
| look up a cached result | `a frozendict you kept, the same object` | 29.3 ns ±13%, 21.28× faster | 27.4 ns ±26%, 22.28× faster | 29.9 ns ±6%, 19.10× faster |
| 1,000 reads | `dict` | 21.5 µs ±27%, baseline | 25.1 µs ±16%, baseline | 24.5 µs ±11%, baseline |
| 1,000 reads | `MappingProxyType` | 25 µs ±27%, within noise | 19 µs ±17%, within noise | 26.3 µs ±13%, within noise |
| 1,000 reads | `frozendict` | 19.8 µs ±6%, within noise | 25.4 µs ±16%, within noise | 23.8 µs ±11%, within noise |
| defensive copy | `dict(d)` | 95.9 ns ±25%, baseline | 74.4 ns ±2%, baseline | 102 ns ±3%, baseline |
| defensive copy | `frozendict(fd)` | 39.7 ns ±20%, 2.42× faster | 30.3 ns ±3%, 2.46× faster | 39 ns ±18%, 2.63× faster |

The mapping has ten items.

## Sources

- [PEP 814, Add frozendict built-in type](https://peps.python.org/pep-0814/)
- [`frozendict`](https://docs.python.org/3.15/builtins/stdtypes.html#frozendict)

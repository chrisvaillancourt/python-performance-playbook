# Use tuples as dict keys in hot code

Making a key of two parts and looking it up took 74 ns with a tuple. With a frozen dataclass it was 4.77× slower, and with a `NamedTuple` 2.49×. The dataclass runs Python code to create the key, to hash it and to compare it. A `NamedTuple` only takes longer to create, and then behaves like a tuple.

If the keys exist already and are used again and again, a `NamedTuple` is as fast as a tuple, and the frozen dataclass is still 2.76× slower.

Two nested dicts were the fastest, 1.46× faster than a tuple, because no key has to be made. The code gets more complicated for it.

```python
prices[country, sku]  # a tuple
prices[Key(country, sku)]  # a frozen dataclass runs Python code to create, hash and compare it
```

## Use it when

- A dict or set with a compound key is read in a hot loop, and the keys are frozen dataclasses. Use a `NamedTuple` if you want to keep the names.

## Don't use it when

- The key type protects you from mixing up fields, and the lookups aren't hot.
- You think of a string such as `f"{country}-{sku}"` as the key. Two different pairs can give the same text.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| make a key, look it up | `(country, sku), a tuple` | 74 µs ±21%, baseline | 75.8 µs ±19%, baseline | 76 µs ±20%, baseline |
| make a key, look it up | `NamedTuple` | 184 µs ±12%, 2.49× slower | 207 µs ±15%, 2.73× slower | 190 µs ±16%, 2.50× slower |
| make a key, look it up | `@dataclass(frozen=True)` | 353 µs ±18%, 4.77× slower | 346 µs ±24%, 4.57× slower | 401 µs ±27%, 5.28× slower |
| make a key, look it up | `PRICES[country][sku], nested dicts` | 50.8 µs ±14%, 1.46× faster | 42.9 µs ±10%, 1.77× faster | 54 µs ±6%, 1.41× faster |
| look up with a key that exists | `tuple` | 60.5 µs ±21%, baseline | 53.4 µs ±15%, baseline | 54.3 µs ±9%, baseline |
| look up with a key that exists | `NamedTuple` | 64.9 µs ±25%, within noise | 57 µs ±25%, within noise | 54.4 µs ±11%, within noise |
| look up with a key that exists | `@dataclass(frozen=True)` | 167 µs ±22%, 2.76× slower | 165 µs ±27%, 3.10× slower | 190 µs ±28%, 3.49× slower |

Each variant does 1,000 lookups. The keys and the strings in them are equal to the stored ones, but other objects, as if they came from a file. With the very same strings, comparing is cheaper and the differences are larger: the frozen dataclass was 6.46× slower in an earlier run. In the second case the same 1,000 keys are used again and again, and a tuple remembers its hash.

## Sources

- [`dataclasses`](https://docs.python.org/3.15/library/dataclasses.html#module-contents), on how `frozen=True` creates `__hash__`
- [`typing.NamedTuple`](https://docs.python.org/3.15/library/typing.html#typing.NamedTuple)
- [`Objects/tupleobject.c`](https://github.com/python/cpython/blob/3.15/Objects/tupleobject.c), where `tuple_hash` stores its result

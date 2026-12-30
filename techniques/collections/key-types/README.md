# Use tuples as dict keys in hot code

Making a key of two parts and looking it up took 47 ns with a tuple. With a frozen dataclass it was 6.46× slower, and with a `NamedTuple` 3.17×. The dataclass runs Python code to create the key, to hash it and to compare it. A `NamedTuple` only takes longer to create, and then behaves like a tuple.

If the keys exist already and are used again and again, a `NamedTuple` is as fast as a tuple, and the frozen dataclass is still 4.82× slower.

Two nested dicts were the fastest, 1.27× faster than a tuple, because no key has to be made. That is a small gain for more complicated code.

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
| make a key, look it up | `(country, sku), a tuple` | 46.6 µs ±5%, baseline | 44.7 µs ±13%, baseline | 50.5 µs ±2%, baseline |
| make a key, look it up | `NamedTuple` | 148 µs ±3%, 3.17× slower | 152 µs ±8%, 3.40× slower | 173 µs ±26%, 3.43× slower |
| make a key, look it up | `@dataclass(frozen=True)` | 301 µs ±1%, 6.46× slower | 299 µs ±8%, 6.68× slower | 442 µs ±27%, 8.74× slower |
| make a key, look it up | `PRICES[country][sku], nested dicts` | 36.6 µs ±5%, 1.27× faster | 31 µs ±4%, 1.44× faster | 46.8 µs ±14%, within noise |
| look up with a key that exists | `tuple` | 31.2 µs ±4%, baseline | 35.3 µs ±20%, baseline | 36 µs ±19%, baseline |
| look up with a key that exists | `NamedTuple` | 31.4 µs ±7%, within noise | 34.1 µs ±7%, within noise | 35.1 µs ±10%, within noise |
| look up with a key that exists | `@dataclass(frozen=True)` | 151 µs ±17%, 4.82× slower | 176 µs ±30%, 4.97× slower | 171 µs ±26%, 4.76× slower |

Each variant does 1,000 lookups. The keys are equal to the stored ones, but other objects. In the second case the same 1,000 keys are used again and again, and a tuple remembers its hash.

## Sources

- [`dataclasses`](https://docs.python.org/3.15/library/dataclasses.html#module-contents), on how `frozen=True` creates `__hash__`
- [`typing.NamedTuple`](https://docs.python.org/3.15/library/typing.html#typing.NamedTuple)
- [`Objects/tupleobject.c`](https://github.com/python/cpython/blob/3.15/Objects/tupleobject.c), where `tuple_hash` stores its result

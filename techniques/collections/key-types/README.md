# Use tuples as dict keys in hot code

Making a key of two parts and looking it up took @@time for one: make a key, look it up, tuple@@ with a tuple. With a frozen dataclass it was @@ratio: make a key, look it up, dataclass@@ slower, and with a `NamedTuple` @@ratio: make a key, look it up, NamedTuple@@. The dataclass runs Python code to create the key, to hash it and to compare it. A `NamedTuple` only takes longer to create, and then behaves like a tuple.

With the time to split the parts from a line, the dataclass was @@ratio: split a line, dataclass@@ slower. If the keys exist already and are used again and again, a `NamedTuple` is as fast as a tuple, and the frozen dataclass is still @@ratio: look up with a key that exists, dataclass@@ slower.

Two nested dicts were the fastest, @@ratio: make a key, look it up, nested dicts@@ faster than a tuple, because no key has to be made. With splitting, that was @@ratio: split a line, nested dicts@@. The code gets more complicated for it.

```python
prices[country, sku]  # a tuple
prices[Key(country, sku)]  # a frozen dataclass runs Python code to create, hash and compare it
```

## Use it when

- A dict or set with a compound key is read in a hot loop, and the keys are frozen dataclasses. Use a `NamedTuple` if you want to keep the names.

## Don't use it when

- The key type protects you from mixing up fields, and the lookups aren't hot.
- One dict has keys of several types. A `NamedTuple` is equal to every tuple with the same values, so `UserKey(1)` finds the entry of `OrderKey(1)`. Frozen dataclasses of different types are never equal.
- You think of a string such as `f"{country}-{sku}"` as the key. Two different pairs can give the same text.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 33 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| make a key, look it up | `(country, sku), a tuple` | 62.9 µs ±1%, baseline | 59.6 µs ±6%, baseline | 68.5 µs ±1%, baseline |
| make a key, look it up | `NamedTuple` | 168 µs ±1%, 2.67× slower | 173 µs ±1%, 2.89× slower | 169 µs ±1%, 2.47× slower |
| make a key, look it up | `@dataclass(frozen=True)` | 300 µs ±4%, 4.76× slower | 302 µs ±7%, 5.06× slower | 329 µs ±1%, 4.81× slower |
| make a key, look it up | `PRICES[country][sku], nested dicts` | 42.9 µs ±2%, 1.47× faster | 39.4 µs ±2%, 1.51× faster | 51.3 µs ±2%, 1.34× faster |
| split a line, make a key, look it up | `(country, sku), a tuple` | 142 µs ±1%, baseline | 139 µs ±1%, baseline | 157 µs ±2%, baseline |
| split a line, make a key, look it up | `NamedTuple` | 258 µs ±5%, 1.81× slower | 252 µs ±1%, 1.82× slower | 265 µs ±2%, 1.69× slower |
| split a line, make a key, look it up | `@dataclass(frozen=True)` | 402 µs ±11%, 2.82× slower | 384 µs ±3%, 2.77× slower | 419 µs ±1%, 2.67× slower |
| split a line, make a key, look it up | `PRICES[country][sku], nested dicts` | 129 µs ±1%, 1.11× faster | 122 µs ±2%, 1.14× faster | 145 µs ±2%, 1.08× faster |
| look up with a key that exists | `tuple` | 49 µs ±1%, baseline | 49.8 µs ±1%, baseline | 51.3 µs ±2%, baseline |
| look up with a key that exists | `NamedTuple` | 49.6 µs ±2%, within noise | 50.1 µs ±2%, within noise | 52.5 µs ±1%, within noise |
| look up with a key that exists | `@dataclass(frozen=True)` | 145 µs ±1%, 2.96× slower | 137 µs ±14%, 2.76× slower | 152 µs ±1%, 2.97× slower |

Each variant does 1,000 lookups. The strings in the keys are equal to the stored ones, but other objects, as if they came from a file. In the first and the last case, the same strings or keys are used again and again. Python remembers the hash of a string, and since 3.14 that of a tuple. The strings that are split from a line are new in every round.

## Sources

- [`dataclasses`](https://docs.python.org/3.15/library/dataclasses.html#module-contents), on how `frozen=True` creates `__hash__`
- [`typing.NamedTuple`](https://docs.python.org/3.15/library/typing.html#typing.NamedTuple)
- [`Objects/tupleobject.c`](https://github.com/python/cpython/blob/3.15/Objects/tupleobject.c), where `tuple_hash` stores its result

# Use plain attributes on hot paths, not properties

A property is a function call each time. Reading through `@property` took @@ratio: read, @property, default@@ as long as reading a plain attribute on the default build and @@ratio: read, @property, JIT@@ as long with the JIT. Writing through a property setter took @@ratio: write, @property@@ as long. `__getattr__` was the most expensive way to read (@@ratio: read, __getattr__@@).

`functools.cached_property` saves the computation, not the access. Later reads still took @@ratio: read, @cached_property, computed before@@ as long as a plain attribute. It stores the value in the `__dict__` of the object, and the interpreter's fast path for attributes ends once that dict exists. `vars(obj)` and `obj.__dict__` create it too: after that, every attribute of the object took @@ratio: read, plain attribute, after vars(obj)@@ as long to read.

`__slots__` didn't make reading faster on the default build. Use it for [memory](../construction/README.md), not for access speed.

```python
class Order:
    def __init__(self, items):
        self.items = tuple(items)  # the total stays right only if the items can't change
        self.total = sum(item.price for item in self.items)
```

You can start with a plain attribute and turn it into a property later without changing any caller, so there is no need for "just in case" getters.

## Use it when

- A loop reads the attribute many thousands of times.
- The property only returns another attribute. Rename the attribute and delete the property.
- The value doesn't change: compute it in `__init__`. Use `cached_property` if it is expensive and many objects never need it. It doesn't work in a class with `slots=True`.

## Don't use it when

- The property checks or computes something that callers rely on. Read it once before the loop and keep the value in a local name.
- The access isn't in a hot loop. The difference is about @@time: read, (@property − plain attribute) / 1,000@@ for each read.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 6 of 27 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read | `plain attribute` | 10.2 µs ±3%, baseline | 6.5 µs ±1%, baseline | 11.9 µs ±7%, baseline |
| read | `__slots__` | 10.2 µs ±4%, within noise | 6.09 µs ±2%, 1.07× faster | 12.2 µs ±14%, within noise |
| read | `@property` | 18.2 µs ±2%, 1.78× slower | 14.6 µs ±1%, 2.24× slower | 20 µs ±1%, 1.68× slower |
| read | `@cached_property, computed before` | 16.9 µs ±1%, 1.66× slower | 14.9 µs ±9%, 2.30× slower | 18.5 µs ±2%, 1.56× slower |
| read | `plain attribute, after vars(obj)` | 16 µs ±0%, 1.56× slower | 13.7 µs ±10%, 2.11× slower | 18.9 µs ±22%, 1.60× slower |
| read | `__getattr__` | 46.7 µs ±2%, 4.58× slower | 45.2 µs ±1%, 6.96× slower | 56.2 µs ±21%, 4.74× slower |
| write | `plain attribute` | 7.67 µs ±7%, baseline | 5.31 µs ±1%, baseline | 19.2 µs ±1%, baseline |
| write | `__slots__` | 8.82 µs ±11%, within noise | 4.5 µs ±1%, 1.18× faster | 19.9 µs ±9%, within noise |
| write | `@property` | 34.4 µs ±1%, 4.49× slower | 34.9 µs ±12%, 6.57× slower | 45.3 µs ±17%, 2.35× slower |

Each run reads or writes the attribute of 1,000 objects.

## Sources

- [`property`](https://docs.python.org/3.15/builtins/functions.html#property)
- [`functools.cached_property`](https://docs.python.org/3.15/library/functools.html#functools.cached_property)
- [How objects store their attributes](https://github.com/python/cpython/blob/3.15/Objects/object_layout.md)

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 2 of 27 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read | `plain attribute` | 10 µs ±1%, baseline | 6.51 µs ±1%, baseline | 11.7 µs ±1%, baseline |
| read | `__slots__` | 10.1 µs ±1%, within noise | 6.09 µs ±2%, 1.07× faster | 11.7 µs ±0%, within noise |
| read | `@property` | 18 µs ±1%, 1.79× slower | 15.4 µs ±18%, 2.37× slower | 19.9 µs ±1%, 1.70× slower |
| read | `@cached_property, computed before` | 16.9 µs ±1%, 1.69× slower | 14.8 µs ±1%, 2.27× slower | 19.4 µs ±19%, 1.66× slower |
| read | `plain attribute, after vars(obj)` | 15.9 µs ±0%, 1.59× slower | 13.5 µs ±0%, 2.07× slower | 18.1 µs ±0%, 1.55× slower |
| read | `__getattr__` | 45.8 µs ±1%, 4.57× slower | 45.6 µs ±4%, 7.01× slower | 52.8 µs ±1%, 4.52× slower |
| write | `plain attribute` | 7.37 µs ±2%, baseline | 5.31 µs ±1%, baseline | 19.2 µs ±0%, baseline |
| write | `__slots__` | 8.26 µs ±2%, 1.12× slower | 4.47 µs ±1%, 1.19× faster | 19.6 µs ±6%, within noise |
| write | `@property` | 34.1 µs ±1%, 4.63× slower | 34.2 µs ±1%, 6.43× slower | 43.1 µs ±0%, 2.25× slower |

Each run reads or writes the attribute of 1,000 objects.

## Sources

- [`property`](https://docs.python.org/3.15/builtins/functions.html#property)
- [`functools.cached_property`](https://docs.python.org/3.15/library/functools.html#functools.cached_property)
- [How objects store their attributes](https://github.com/python/cpython/blob/3.15/Objects/object_layout.md)

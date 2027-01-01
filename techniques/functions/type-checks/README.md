# Check for a class, not for a runtime protocol

`isinstance(item, Priced)` is slow if `Priced` is a `runtime_checkable` protocol. With attributes in the protocol, it took @@time for one object: isinstance(item, Priced), protocol with attributes, all match@@ for each object, @@ratio: that against the check for the class@@ as long as a check for the class, because it looks up every member of every object in Python.

```python
@runtime_checkable
class Priced(Protocol):
    price: float
    quantity: int

    def total(self) -> float: ...


isinstance(item, Priced)  # looks up every member, because some of them are data
isinstance(item, Product)  # compares the class
```

Python remembers the answer for a class, but only if it is yes, and only if all members belong to the class:

- **Methods, and attributes of a class with `__slots__`**, belong to the class. For objects that match, the check then took @@ratio: protocol with attributes, class with slots@@ to @@ratio: protocol with only methods, all match@@ as long as a check for the class.
- **Attributes that are set on the instance**, as in a plain class or dataclass, are looked up again for each object.
- **After a no**, Python looks at each object as well, because the member might be set there. So with objects that don't match, a protocol with only methods is slow too: @@ratio: protocol with only methods, none match@@ as long as a check for the class. `hasattr(item, "total")` took @@ratio: hasattr against the class, same case@@ as long.

`functools.singledispatch` finds the function for a type in Python too. It took @@time for one call: singledispatch@@ for each call. With a method on each class, the same was @@ratio: item.cost()@@ faster. An `if isinstance(...)` chain, `match` and a dict from type to function were about equal, and @@lowest of the three ratios@@ to @@highest of the three@@ faster than `singledispatch`. The dict doesn't know subclasses, the others do.

## Use it when

- A hot loop asks what kind of object it has. Check the class, or give all classes the method and call it.
- A static type checker already guarantees the protocol. Then no check is needed at run time.

## Don't use it when

- The check runs a few times for each request or file. It costs microseconds.
- The objects come from code you don't control, and any class with the right members must work. Then test one member with `hasattr`, which runs the code of a property, or call the method and handle the error.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| protocol with attributes, all match | `isinstance(item, Priced)` | 2.97 ms ±6%, baseline | 3.06 ms ±18%, baseline | 3.85 ms ±20%, baseline |
| protocol with attributes, all match | `isinstance(item, Product), the class` | 30.8 µs ±3%, 96.59× faster | 24.1 µs ±8%, 126.68× faster | 33.8 µs ±14%, 113.75× faster |
| protocol with attributes, all match | `hasattr for each member` | 83.4 µs ±6%, 35.61× faster | 66.1 µs ±3%, 46.22× faster | 98.8 µs ±20%, 38.98× faster |
| protocol with attributes, none match | `isinstance(item, Priced)` | 1.51 ms ±16%, baseline | 1.9 ms ±41%, baseline | 1.86 ms ±19%, baseline |
| protocol with attributes, none match | `isinstance(item, Product), the class` | 36.2 µs ±2%, 41.67× faster | 40.3 µs ±27%, 47.14× faster | 50.1 µs ±26%, 37.11× faster |
| protocol with attributes, none match | `hasattr for each member` | 39.9 µs ±11%, 37.83× faster | 31 µs ±6%, 61.30× faster | 52.8 µs ±22%, 35.24× faster |
| protocol with attributes, class with slots | `isinstance(item, Priced)` | 186 µs ±3%, baseline | 182 µs ±18%, baseline | 332 µs ±23%, baseline |
| protocol with attributes, class with slots | `isinstance(item, SlotProduct), the class` | 30.6 µs ±2%, 6.06× faster | 26.9 µs ±23%, 6.78× faster | 39.3 µs ±21%, 8.45× faster |
| protocol with only methods, all match | `isinstance(item, HasTotal)` | 214 µs ±35%, baseline | 207 µs ±24%, baseline | 326 µs ±28%, baseline |
| protocol with only methods, all match | `isinstance(item, Product), the class` | 31.4 µs ±6%, 6.82× faster | 27.4 µs ±24%, 7.57× faster | 43.2 µs ±28%, 7.55× faster |
| protocol with only methods, all match | `hasattr(item, "total")` | 45.9 µs ±5%, 4.67× faster | 45.3 µs ±18%, 4.58× faster | 62.9 µs ±25%, 5.18× faster |
| three types, one function each | `singledispatch` | 233 µs ±24%, baseline | 218 µs ±14%, baseline | 352 µs ±21%, baseline |
| three types, one function each | `if isinstance(...)` | 63.5 µs ±30%, 3.67× faster | 42.6 µs ±21%, 5.13× faster | 83.5 µs ±22%, 4.21× faster |
| three types, one function each | `match item: case Product()` | 59.7 µs ±22%, 3.90× faster | 40.9 µs ±5%, 5.34× faster | 77 µs ±25%, 4.57× faster |
| three types, one function each | `dict of functions by type(item)` | 62.5 µs ±24%, 3.73× faster | 39.4 µs ±8%, 5.53× faster | 63.2 µs ±23%, 5.57× faster |
| three types, one function each | `item.cost(), a method of each class` | 33.7 µs ±21%, 6.91× faster | 26.4 µs ±7%, 8.26× faster | 41.7 µs ±23%, 8.42× faster |

Each variant checks 1,000 objects.

## Sources

- [`typing.runtime_checkable`](https://docs.python.org/3.15/library/typing.html#typing.runtime_checkable), whose documentation warns that the check is surprisingly slow
- [`Lib/typing.py`](https://github.com/python/cpython/blob/3.15/Lib/typing.py), where `_ProtocolMeta.__instancecheck__` goes on to the object after a no
- [`functools.singledispatch`](https://docs.python.org/3.15/library/functools.html#functools.singledispatch)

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 25 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| protocol with attributes, all match | `isinstance(item, Priced)` | 3.09 ms ±10%, baseline | 3.25 ms ±22%, baseline | 4.1 ms ±26%, baseline |
| protocol with attributes, all match | `isinstance(item, Product), the class` | 32.6 µs ±17%, 95.07× faster | 27 µs ±22%, 120.51× faster | 32.6 µs ±1%, 125.94× faster |
| protocol with attributes, all match | `hasattr for each member` | 85.1 µs ±5%, 36.35× faster | 66 µs ±2%, 49.22× faster | 91.8 µs ±1%, 44.71× faster |
| protocol with attributes, none match | `isinstance(item, Priced)` | 1.5 ms ±5%, baseline | 1.53 ms ±18%, baseline | 1.8 ms ±9%, baseline |
| protocol with attributes, none match | `isinstance(item, Product), the class` | 40.2 µs ±23%, 37.28× faster | 30 µs ±1%, 50.91× faster | 41.3 µs ±1%, 43.55× faster |
| protocol with attributes, class with slots | `isinstance(item, Priced)` | 190 µs ±8%, baseline | 200 µs ±25%, baseline | 253 µs ±1%, baseline |
| protocol with attributes, class with slots | `isinstance(item, SlotProduct), the class` | 31.1 µs ±1%, 6.10× faster | 29.5 µs ±26%, 6.79× faster | 34.7 µs ±20%, 7.30× faster |
| protocol with only methods, all match | `isinstance(item, HasTotal)` | 203 µs ±25%, baseline | 179 µs ±16%, baseline | 292 µs ±21%, baseline |
| protocol with only methods, all match | `isinstance(item, Product), the class` | 33.5 µs ±24%, 6.07× faster | 24.5 µs ±5%, 7.32× faster | 35.3 µs ±23%, 8.26× faster |
| protocol with only methods, none match | `isinstance(item, HasTotal)` | 1.59 ms ±19%, baseline | 1.41 ms ±5%, baseline | 1.8 ms ±11%, baseline |
| protocol with only methods, none match | `isinstance(item, Product), the class` | 37.3 µs ±4%, 42.54× faster | 31.5 µs ±18%, 44.71× faster | 41.4 µs ±3%, 43.48× faster |
| protocol with only methods, none match | `hasattr(item, "total")` | 37.2 µs ±2%, 42.65× faster | 30.9 µs ±8%, 45.50× faster | 39.8 µs ±1%, 45.14× faster |
| three types, one function each | `singledispatch` | 218 µs ±21%, baseline | 198 µs ±1%, baseline | 280 µs ±18%, baseline |
| three types, one function each | `if isinstance(...)` | 62.8 µs ±30%, 3.47× faster | 37.3 µs ±1%, 5.32× faster | 55.9 µs ±0%, 5.02× faster |
| three types, one function each | `match item: case Product()` | 74.2 µs ±29%, 2.94× faster | 40 µs ±2%, 4.97× faster | 61.4 µs ±2%, 4.56× faster |
| three types, one function each | `dict of functions by type(item)` | 61.4 µs ±18%, 3.54× faster | 38.6 µs ±1%, 5.14× faster | 56.2 µs ±3%, 4.99× faster |
| three types, one function each | `item.cost(), a method of each class` | 38.7 µs ±27%, 5.63× faster | 25.8 µs ±14%, 7.68× faster | 35.2 µs ±2%, 7.98× faster |

Each variant checks 1,000 objects.

## Sources

- [`typing.runtime_checkable`](https://docs.python.org/3.15/library/typing.html#typing.runtime_checkable), whose documentation warns that the check is surprisingly slow
- [`Lib/typing.py`](https://github.com/python/cpython/blob/3.15/Lib/typing.py), where `_ProtocolMeta.__instancecheck__` goes on to the object after a no
- [`functools.singledispatch`](https://docs.python.org/3.15/library/functools.html#functools.singledispatch)

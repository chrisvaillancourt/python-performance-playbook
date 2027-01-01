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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 6 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| protocol with attributes, all match | `isinstance(item, Priced)` | 2.89 ms ±2%, baseline | 2.78 ms ±2%, baseline | 3.45 ms ±2%, baseline |
| protocol with attributes, all match | `isinstance(item, Product), the class` | 30 µs ±1%, 96.17× faster | 23.2 µs ±1%, 119.45× faster | 32.4 µs ±1%, 106.36× faster |
| protocol with attributes, all match | `hasattr for each member` | 80.4 µs ±2%, 35.90× faster | 64.6 µs ±1%, 42.98× faster | 91.6 µs ±1%, 37.64× faster |
| protocol with attributes, none match | `isinstance(item, Priced)` | 1.46 ms ±4%, baseline | 1.36 ms ±4%, baseline | 1.72 ms ±1%, baseline |
| protocol with attributes, none match | `isinstance(item, Product), the class` | 35.6 µs ±1%, 40.97× faster | 29.1 µs ±1%, 46.82× faster | 41.3 µs ±1%, 41.56× faster |
| protocol with attributes, class with slots | `isinstance(item, Priced)` | 180 µs ±1%, baseline | 173 µs ±17%, baseline | 255 µs ±1%, baseline |
| protocol with attributes, class with slots | `isinstance(item, SlotProduct), the class` | 30.2 µs ±1%, 5.97× faster | 23.5 µs ±1%, 7.35× faster | 32.5 µs ±1%, 7.84× faster |
| protocol with only methods, all match | `isinstance(item, HasTotal)` | 181 µs ±1%, baseline | 168 µs ±3%, baseline | 254 µs ±2%, baseline |
| protocol with only methods, all match | `isinstance(item, Product), the class` | 30.5 µs ±1%, 5.94× faster | 23.4 µs ±1%, 7.16× faster | 32.3 µs ±1%, 7.84× faster |
| protocol with only methods, none match | `isinstance(item, HasTotal)` | 1.45 ms ±1%, baseline | 1.38 ms ±2%, baseline | 1.73 ms ±3%, baseline |
| protocol with only methods, none match | `isinstance(item, Product), the class` | 35.9 µs ±1%, 40.49× faster | 30.3 µs ±15%, 45.65× faster | 41.1 µs ±1%, 42.09× faster |
| protocol with only methods, none match | `hasattr(item, "total")` | 36.6 µs ±2%, 39.76× faster | 31.8 µs ±15%, 43.48× faster | 39.5 µs ±0%, 43.77× faster |
| three types, one function each | `singledispatch` | 189 µs ±1%, baseline | 207 µs ±15%, baseline | 256 µs ±1%, baseline |
| three types, one function each | `if isinstance(...)` | 50.8 µs ±1%, 3.72× faster | 37.6 µs ±7%, 5.50× faster | 58.6 µs ±19%, 4.37× faster |
| three types, one function each | `match item: case Product()` | 53.8 µs ±1%, 3.52× faster | 39.5 µs ±0%, 5.23× faster | 60.9 µs ±0%, 4.21× faster |
| three types, one function each | `dict of functions by type(item)` | 50.9 µs ±1%, 3.72× faster | 39.5 µs ±13%, 5.23× faster | 55.3 µs ±1%, 4.63× faster |
| three types, one function each | `item.cost(), a method of each class` | 30.2 µs ±3%, 6.26× faster | 25.4 µs ±9%, 8.16× faster | 34.9 µs ±1%, 7.34× faster |

Each variant checks 1,000 objects.

## Sources

- [`typing.runtime_checkable`](https://docs.python.org/3.15/library/typing.html#typing.runtime_checkable), whose documentation warns that the check is surprisingly slow
- [`Lib/typing.py`](https://github.com/python/cpython/blob/3.15/Lib/typing.py), where `_ProtocolMeta.__instancecheck__` goes on to the object after a no
- [`functools.singledispatch`](https://docs.python.org/3.15/library/functools.html#functools.singledispatch)

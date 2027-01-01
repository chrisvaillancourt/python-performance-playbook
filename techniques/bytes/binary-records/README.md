# Decode binary records with one `struct.Struct`, and calculate with NumPy

`Struct.iter_unpack` was @@ratio: iter_unpack against struct.unpack on slices, 5,000 records to tuples@@ than `struct.unpack` on a slice for each record, and `unpack_from` in a loop @@ratio: unpack_from against struct.unpack on slices, 5,000 records to tuples@@.

If you only calculate with the values, let NumPy read the same layout. It added up one field of 5,000 records @@ratio: NumPy against the iter_unpack loop, 5,000 records@@ than a loop over `iter_unpack`, of 100 records @@ratio: NumPy against the iter_unpack loop, 100 records@@ and of 10 records @@ratio: NumPy against the iter_unpack loop, 10 records@@. Without NumPy, `array("d", data)` or a cast `memoryview` saves `struct` when all values have one type: @@ratio: array against struct.unpack, add up 5,000 doubles@@ and @@ratio: memoryview.cast against struct.unpack, add up 5,000 doubles@@.

```python
RECORD = struct.Struct("<IHd")  # once, at module level
for number, flags, value in RECORD.iter_unpack(data):
    ...

LAYOUT = np.dtype([("number", "<u4"), ("flags", "<u2"), ("value", "<f8")])
total = np.frombuffer(data, LAYOUT)["value"].sum()

values = memoryview(data).cast("d")  # numbers in the machine's byte order
```

## Use it when

- `struct`: you read file formats or network protocols with fixed-size records.
- NumPy: you calculate with a hundred records or more.

## Don't use it when

- The records have variable length. Read the header with `unpack_from(data, offset)`, then slice the body.
- NumPy: you multiply or add small integers. They overflow without an error, so convert them first with `.astype(int)`.
- The data comes from a machine with another byte order. `array` and `cast` don't convert. `struct` and NumPy do, with `<` or `>`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| records of three fields | `slice, then convert each field` | 1.41 ms ±4%, baseline | 1.46 ms ±2%, baseline | 1.5 ms ±1%, baseline |
| records of three fields | `RECORD.unpack_from(data, start)` | 392 µs ±1%, 3.60× faster | 362 µs ±2%, 4.03× faster | 337 µs ±2%, 4.47× faster |
| records of three fields | `RECORD.iter_unpack(data)` | 290 µs ±2%, 4.87× faster | 277 µs ±1%, 5.28× faster | 177 µs ±1%, 8.48× faster |
| add up 5,000 doubles | `struct.unpack("=5000d", data)` | 66.8 µs ±2%, baseline | 62.2 µs ±2%, baseline | 59.9 µs ±2%, baseline |
| add up 5,000 doubles | `array("d", data)` | 23.5 µs ±2%, 2.84× faster | 22.5 µs ±2%, 2.76× faster | 39 µs ±2%, 1.53× faster |
| add up 5,000 doubles | `memoryview(data).cast("d")` | 26.7 µs ±1%, 2.50× faster | 26 µs ±2%, 2.39× faster | 42.5 µs ±1%, 1.41× faster |

## Sources

- [`struct.Struct.iter_unpack`](https://docs.python.org/3.15/library/struct.html#struct.Struct.iter_unpack)
- [`memoryview.cast`](https://docs.python.org/3.15/builtins/stdtypes.html#memoryview.cast)
- [`numpy.frombuffer`](https://numpy.org/doc/stable/reference/generated/numpy.frombuffer.html)

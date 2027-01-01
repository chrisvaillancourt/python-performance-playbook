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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 31 of 39 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 5,000 records to tuples | `struct.unpack("<IHd", data[a:b])` | 837 µs ±25%, baseline | 772 µs ±26%, baseline | 657 µs ±21%, baseline |
| 5,000 records to tuples | `RECORD.unpack_from(data, start)` | 572 µs ±30%, within noise | 506 µs ±25%, within noise | 480 µs ±28%, within noise |
| 5,000 records to tuples | `RECORD.iter_unpack(data)` | 430 µs ±21%, 1.95× faster | 376 µs ±28%, 2.05× faster | 258 µs ±13%, 2.55× faster |
| add up a field, 10 records | `loop over RECORD.iter_unpack(data)` | 521 ns ±5%, baseline | 592 ns ±30%, baseline | 628 ns ±24%, baseline |
| add up a field, 10 records | `np.frombuffer(data, layout)["value"].sum()` | 1.46 µs ±29%, 2.80× slower | 941 ns ±3%, 1.59× slower | 1.09 µs ±24%, 1.74× slower |
| add up a field, 100 records | `loop over RECORD.iter_unpack(data)` | 4.96 µs ±25%, baseline | 4.17 µs ±11%, baseline | 5.71 µs ±28%, baseline |
| add up a field, 100 records | `np.frombuffer(data, layout)["value"].sum()` | 1.15 µs ±23%, 4.31× faster | 1.21 µs ±28%, 3.46× faster | 1.01 µs ±2%, 5.63× faster |
| add up a field, 5,000 records | `loop over RECORD.iter_unpack(data)` | 251 µs ±17%, baseline | 215 µs ±4%, baseline | 262 µs ±22%, baseline |
| add up a field, 5,000 records | `np.frombuffer(data, layout)["value"].sum()` | 4.33 µs ±24%, 58.01× faster | 3.86 µs ±32%, 55.81× faster | 3.59 µs ±20%, 72.87× faster |
| add up 5,000 doubles | `struct.unpack("=5000d", data)` | 80 µs ±18%, baseline | 71.1 µs ±12%, baseline | 67.5 µs ±16%, baseline |
| add up 5,000 doubles | `array("d", data)` | 24.9 µs ±7%, 3.21× faster | 24.1 µs ±3%, 2.95× faster | 41.5 µs ±5%, 1.63× faster |
| add up 5,000 doubles | `memoryview(data).cast("d")` | 29.6 µs ±21%, 2.70× faster | 34.3 µs ±27%, 2.07× faster | 44.4 µs ±4%, 1.52× faster |
| add up 5,000 doubles | `np.frombuffer(data).sum()` | 2.18 µs ±28%, 36.65× faster | 1.72 µs ±25%, 41.26× faster | 1.61 µs ±23%, 41.97× faster |

## Sources

- [`struct.Struct.iter_unpack`](https://docs.python.org/3.15/library/struct.html#struct.Struct.iter_unpack)
- [`memoryview.cast`](https://docs.python.org/3.15/builtins/stdtypes.html#memoryview.cast)
- [`numpy.frombuffer`](https://numpy.org/doc/stable/reference/generated/numpy.frombuffer.html)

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 10 of 39 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 5,000 records to tuples | `struct.unpack("<IHd", data[a:b])` | 655 µs ±9%, baseline | 597 µs ±1%, baseline | 581 µs ±2%, baseline |
| 5,000 records to tuples | `RECORD.unpack_from(data, start)` | 455 µs ±8%, 1.44× faster | 485 µs ±39%, within noise | 397 µs ±1%, 1.46× faster |
| 5,000 records to tuples | `RECORD.iter_unpack(data)` | 408 µs ±31%, 1.60× faster | 347 µs ±15%, 1.72× faster | 228 µs ±1%, 2.55× faster |
| add up a field, 10 records | `loop over RECORD.iter_unpack(data)` | 544 ns ±22%, baseline | 459 ns ±1%, baseline | 518 ns ±1%, baseline |
| add up a field, 10 records | `np.frombuffer(data, layout)["value"].sum()` | 968 ns ±3%, 1.78× slower | 981 ns ±25%, 2.14× slower | 958 ns ±2%, 1.85× slower |
| add up a field, 100 records | `loop over RECORD.iter_unpack(data)` | 4.16 µs ±2%, baseline | 4.03 µs ±1%, baseline | 4.47 µs ±2%, baseline |
| add up a field, 100 records | `np.frombuffer(data, layout)["value"].sum()` | 1 µs ±2%, 4.14× faster | 1.13 µs ±30%, 3.57× faster | 1 µs ±1%, 4.45× faster |
| add up a field, 5,000 records | `loop over RECORD.iter_unpack(data)` | 216 µs ±1%, baseline | 221 µs ±14%, baseline | 237 µs ±1%, baseline |
| add up a field, 5,000 records | `np.frombuffer(data, layout)["value"].sum()` | 3.36 µs ±1%, 64.25× faster | 3.38 µs ±7%, 65.43× faster | 3.33 µs ±1%, 71.26× faster |
| add up 5,000 doubles | `struct.unpack("=5000d", data)` | 71.8 µs ±16%, baseline | 67.7 µs ±2%, baseline | 64 µs ±1%, baseline |
| add up 5,000 doubles | `array("d", data)` | 25.3 µs ±18%, 2.84× faster | 25.1 µs ±13%, 2.70× faster | 39.9 µs ±1%, 1.60× faster |
| add up 5,000 doubles | `memoryview(data).cast("d")` | 27.7 µs ±2%, 2.59× faster | 27.8 µs ±2%, 2.44× faster | 43.4 µs ±3%, 1.47× faster |
| add up 5,000 doubles | `np.frombuffer(data).sum()` | 1.47 µs ±0%, 48.89× faster | 1.45 µs ±1%, 46.76× faster | 1.46 µs ±3%, 43.67× faster |

## Sources

- [`struct.Struct.iter_unpack`](https://docs.python.org/3.15/library/struct.html#struct.Struct.iter_unpack)
- [`memoryview.cast`](https://docs.python.org/3.15/builtins/stdtypes.html#memoryview.cast)
- [`numpy.frombuffer`](https://numpy.org/doc/stable/reference/generated/numpy.frombuffer.html)

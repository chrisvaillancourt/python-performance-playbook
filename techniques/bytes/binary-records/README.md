# Decode binary records with one `struct.Struct`

`Struct.iter_unpack` was 4.87× faster than slicing out each field and converting it, and `unpack_from` in a loop was 3.60× faster. When all the values have one type, skip `struct`: `array("d", data)` summed 5,000 doubles in 23.5 µs, and a cast `memoryview` in 26.7 µs, with nothing copied.

```python
RECORD = struct.Struct("<IHd")  # once, at module level

for number, flags, value in RECORD.iter_unpack(data):
    ...

values = memoryview(data).cast("d")  # numbers in the machine's byte order
```

## Use it when

- You read file formats or network protocols with fixed-size records.

## Don't use it when

- The records have variable length. Read the header with `unpack_from(data, offset)`, then slice the body.
- There are millions of records and you calculate with them. `numpy.frombuffer(data, dtype=...)` reads the same layout into an array.
- The data comes from a machine with another byte order. `array` and `cast` don't convert. `struct` does, with `<` or `>`.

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

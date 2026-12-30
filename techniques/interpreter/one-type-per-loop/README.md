# Keep a hot loop to one type

The interpreter specializes each instruction for the type it keeps seeing. A loop that read one attribute was 1.29× slower when the objects came from two classes and 1.47× slower with six, although every class was identical. Going through the same objects one class after another brought it back to within 3% of a single class. With the JIT, grouping didn't help: six classes were about 2× slower in any order.

```python
# Slower: each `record.value` may see any class
for record in mixed_records:
    total += record.value

# Faster: the instruction stays specialized for a whole group
for records in records_by_class.values():
    for record in records:
        total += record.value
```

The same applies to values. Arithmetic on a mix of `int` and `float` was 1.60× slower than on integers alone. Floats alone were 1.28× slower, so converting everything to `float` still wins.

## Use it when

- A loop runs millions of times over objects from several classes, and you can give them one class or, without the JIT, group them by class.
- A numeric list mixes `int` and `float`. Convert it once at the start.

## Don't use it when

- The method you call does real work. The lookup costs a few nanoseconds for each item, and the work hides it.
- Grouping would mean sorting or copying the data only for this. That can easily cost more than it saves.
- The classes differ in different functions. Specialization is per instruction, so only mixing them at the same line matters.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read an attribute | `one class` | 72.2 µs ±1%, baseline | 50.5 µs ±1%, baseline | 86.4 µs ±2%, baseline |
| read an attribute | `two classes` | 93.2 µs ±6%, 1.29× slower | 61.7 µs ±1%, 1.22× slower | 110 µs ±2%, 1.28× slower |
| read an attribute | `six classes` | 106 µs ±1%, 1.47× slower | 100 µs ±1%, 1.98× slower | 123 µs ±1%, 1.43× slower |
| read an attribute | `six classes, grouped by class` | 74.6 µs ±1%, 1.03× slower | 99.7 µs ±1%, 1.97× slower | 89.7 µs ±2%, 1.04× slower |
| multiply and add | `all int` | 79.5 µs ±0%, baseline | 58.7 µs ±1%, baseline | 98.3 µs ±1%, baseline |
| multiply and add | `all float` | 102 µs ±1%, 1.28× slower | 63.8 µs ±5%, 1.09× slower | 133 µs ±2%, 1.35× slower |
| multiply and add | `int and float mixed` | 128 µs ±1%, 1.60× slower | 83.8 µs ±2%, 1.43× slower | 147 µs ±1%, 1.49× slower |

Each run goes over 6,000 objects or numbers.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [`dis`, whose `--specialized` option shows the specialized instructions](https://docs.python.org/3.15/library/dis.html)

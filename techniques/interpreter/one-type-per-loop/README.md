# Keep a hot loop to one type

The interpreter specializes each instruction for the type it keeps seeing. A loop that read one attribute was @@ratio: attribute, "two classes"@@ slower when the objects came from two classes and @@ratio: attribute, "six classes"@@ slower with six, although every class was identical. Going through the same objects one class after another brought it back to @@ratio or "the speed of a single class": attribute, "six classes, grouped before"@@. With the JIT, grouping @@check in the JIT column: didn't help, and six classes took N× as long in any order@@.

```python
# Slower: each `record.value` may see any class
for record in mixed_records:
    total += record.value

# Faster: the instruction stays specialized for a whole group
for records in records_by_class.values():
    for record in records:
        total += record.value
```

The same applies to values. A loop that multiplied and added a mix of `int` and `float` was @@ratio: multiply, "converted to float before"@@ faster once all of them were `float`.

Do this once for data that you go over many times. For a single pass it costs more than it saves. Grouping the objects first took @@attribute: "six classes, grouped each time" / "six classes"@@ as long as reading them mixed, and converting the numbers first @@ratio: multiply, "converted to float each time"@@ as long as adding them up mixed.

## Use it when

- Loops run millions of times over the same objects from several classes, and you can give them one class or, without the JIT, group them by class.
- You go over a list with both `int` and `float` many times. Create it as `float`, or convert it once with `list(map(float, numbers))`. Integers above 2**53 get rounded.

## Don't use it when

- You go over the data once or twice.
- The method you call does real work. The lookup costs a few nanoseconds for each item, and the work hides it.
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

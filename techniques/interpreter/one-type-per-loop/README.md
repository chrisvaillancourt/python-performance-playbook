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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 15 of 27 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read an attribute | `one class` | 86.6 µs ±24%, baseline | 63.8 µs ±34%, baseline | 90.7 µs ±1%, baseline |
| read an attribute | `two classes` | 136 µs ±4%, 1.57× slower | 105 µs ±21%, within noise | 151 µs ±9%, 1.67× slower |
| read an attribute | `six classes` | 127 µs ±3%, 1.46× slower | 126 µs ±16%, 1.98× slower | 141 µs ±1%, 1.55× slower |
| read an attribute | `six classes, grouped before` | 80.3 µs ±5%, within noise | 112 µs ±23%, 1.75× slower | 108 µs ±20%, within noise |
| read an attribute | `six classes, grouped each time` | 241 µs ±3%, 2.78× slower | 260 µs ±13%, 4.07× slower | 345 µs ±27%, 3.80× slower |
| multiply and add | `int and float mixed` | 174 µs ±2%, baseline | 136 µs ±2%, baseline | 209 µs ±24%, baseline |
| multiply and add | `converted to float before` | 88.4 µs ±10%, 1.97× faster | 51.3 µs ±16%, 2.65× faster | 192 µs ±22%, within noise |
| multiply and add | `converted to float each time` | 228 µs ±15%, 1.31× slower | 198 µs ±14%, 1.45× slower | 330 µs ±20%, 1.58× slower |
| multiply and add | `all int from the start` | 88.8 µs ±16%, 1.96× faster | 62.3 µs ±2%, 2.18× faster | 102 µs ±3%, 2.05× faster |

Each run goes over 6,000 objects or numbers.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [`dis`, whose `--specialized` option shows the specialized instructions](https://docs.python.org/3.15/library/dis.html)

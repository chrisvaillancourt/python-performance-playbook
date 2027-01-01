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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 9 of 27 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read an attribute | `one class` | 77.3 µs ±6%, baseline | 54.6 µs ±19%, baseline | 98.7 µs ±16%, baseline |
| read an attribute | `two classes` | 138 µs ±2%, 1.78× slower | 93.7 µs ±2%, 1.72× slower | 153 µs ±4%, 1.55× slower |
| read an attribute | `six classes` | 128 µs ±4%, 1.66× slower | 121 µs ±1%, 2.21× slower | 148 µs ±11%, 1.50× slower |
| read an attribute | `six classes, grouped before` | 87.7 µs ±25%, within noise | 108 µs ±17%, 1.98× slower | 95.6 µs ±6%, within noise |
| read an attribute | `six classes, grouped each time` | 241 µs ±2%, 3.11× slower | 247 µs ±9%, 4.52× slower | 285 µs ±2%, 2.88× slower |
| multiply and add | `int and float mixed` | 176 µs ±7%, baseline | 143 µs ±14%, baseline | 202 µs ±19%, baseline |
| multiply and add | `converted to float before` | 90.4 µs ±17%, 1.95× faster | 49.9 µs ±4%, 2.87× faster | 156 µs ±2%, 1.30× faster |
| multiply and add | `converted to float each time` | 210 µs ±1%, 1.19× slower | 203 µs ±17%, 1.42× slower | 283 µs ±2%, 1.40× slower |
| multiply and add | `all int from the start` | 85.2 µs ±4%, 2.07× faster | 64 µs ±8%, 2.23× faster | 101 µs ±4%, 2.01× faster |

Each run goes over 6,000 objects or numbers.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [`dis`, whose `--specialized` option shows the specialized instructions](https://docs.python.org/3.15/library/dis.html)

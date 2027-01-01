# Keep a hot loop to one type

The interpreter specializes each instruction for the type it keeps seeing. A loop that read one attribute was 1.5 to 1.8× slower when the objects came from two or six classes in random order, although every class was identical. Going through the same objects one class after another was as fast as a single class. With the JIT, grouping hardly helped: six classes took about twice as long as one in any order.

```python
# Slower: each `record.value` may see any class
for record in mixed_records:
    total += record.value

# Faster: the instruction stays specialized for a whole group
for records in records_by_class.values():
    for record in records:
        total += record.value
```

The same applies to values. A loop that multiplied and added a mix of `int` and `float` was about 2× faster once everything in it was `float`: the list, the start value and the constant (`number * 2.0`, not `number * 2`). With only the list converted, it was @@ratio, default: multiply and add / converted to float before, constants int@@ faster. On the free-threaded build the gain was small and not clear.

Do this once for data that you go over several times. In a single pass it costs more than it saves: grouping the objects first took about 1.9× as long as reading them mixed, and converting the numbers first 1.2 to 1.3×. By these times, converting pays off from the second pass, and grouping from the fourth.

## Use it when

- Loops run millions of times over the same objects from several classes, and you can give them one class or, without the JIT, group them by class.
- You go over a list with both `int` and `float` more than once. Create it as `float`, or convert it once with `list(map(float, numbers))`, and write the constants in the loop as floats too. Integers above 2**53 get rounded.

## Don't use it when

- You go over the data only once.
- The method you call does real work. The lookup costs a few nanoseconds for each item, and the work hides it.
- The classes differ in different functions. Specialization is per instruction, so only mixing them at the same line matters.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read an attribute | `one class` | 76 µs ±1%, baseline | 52.3 µs ±1%, baseline | 90.5 µs ±2%, baseline |
| read an attribute | `two classes` | 134 µs ±2%, 1.76× slower | 98.1 µs ±15%, 1.88× slower | 150 µs ±8%, 1.65× slower |
| read an attribute | `six classes` | 134 µs ±22%, 1.77× slower | 121 µs ±1%, 2.31× slower | 141 µs ±1%, 1.56× slower |
| read an attribute | `six classes, grouped before` | 79.3 µs ±2%, 1.04× slower | 104 µs ±1%, 1.99× slower | 94.7 µs ±2%, 1.05× slower |
| read an attribute | `six classes, grouped each time` | 243 µs ±4%, 3.20× slower | 272 µs ±22%, 5.21× slower | 277 µs ±1%, 3.06× slower |
| multiply and add | `int and float mixed` | 172 µs ±1%, baseline | 138 µs ±9%, baseline | 184 µs ±4%, baseline |
| multiply and add | `converted to float before` | 85.7 µs ±3%, 2.00× faster | 50.3 µs ±8%, 2.74× faster | 155 µs ±1%, 1.19× faster |
| multiply and add | `converted to float before, constants int` | 108 µs ±1%, 1.59× faster | 68.4 µs ±9%, 2.02× faster | 170 µs ±0%, 1.08× faster |
| multiply and add | `converted to float each time` | 210 µs ±1%, 1.22× slower | 184 µs ±1%, 1.33× slower | 298 µs ±15%, 1.61× slower |
| multiply and add | `all int from the start` | 83.7 µs ±1%, 2.05× faster | 62.2 µs ±9%, 2.22× faster | 99.4 µs ±1%, 1.86× faster |

Each run goes over 6,000 objects or numbers.

## Sources

- [PEP 659: Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [`dis`, whose `--specialized` option shows the specialized instructions](https://docs.python.org/3.15/library/dis.html)

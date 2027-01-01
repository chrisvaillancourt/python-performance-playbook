# Don't make an object for each row if you only need totals

Adding up waiting times by user for 100,000 records was @@ratio: total by user, 100,000 records, added up while reading@@ faster in the loop that reads them than by first making an object for each record, grouping the objects, and then going through the groups. For 1,000 records it was @@ratio: total by user, 1,000 records, added up while reading@@.

The objects cost more the more of them there are. With 1,000 records, grouping them and adding up took @@time for one record: the steps, 1,000 records, group them and add up@@ for each record, and with 100,000 records @@time for one record: the steps, 100,000 records, group them and add up@@, with the same Python code. Making the objects went from @@time for one record: the steps, 1,000 records, make the objects@@ to @@time for one record: the steps, 100,000 records, make the objects@@. The garbage collector adds to that, because it looks through the objects again and again: without it, the slow version took @@time: total by user, 100,000 records, gc.disable()@@ in place of @@time: total by user, 100,000 records, an object for each@@.

The likely reason is where the objects lie in memory. A loop over a million records took @@ratio: 1,000,000 records, shuffled@@ as long when the same records were visited in random order. For 100,000 records it was @@ratio: 100,000 records, shuffled@@. For 1,000 records, which fit into the processor's cache, the order made @@compare: 1,000 records, shuffled, or "next to no difference" if within noise@@.

```python
# An object for each request, spread over the memory, then visited again and again
groups = defaultdict(list)
for request in requests:
    groups[request.user].append(request)
totals = {user: sum([item.ms for item in group]) for user, group in groups.items()}

# Added up while reading
totals = defaultdict(float)
for user, ms in rows:
    totals[user] += ms
```

In a fresh process, new objects lie next to each other in the order they are made, so a loop in that order reads the memory from front to back, which processors are good at. Sorting or grouping the objects doesn't move them. It only makes a list of addresses in another order, and every step of the next loop may have to wait for the main memory.

If you do need the objects, go through them in the order they were made where you can.

## Use it when

- A program reads hundreds of thousands of rows and reports counts, sums or groups.
- A profile shows much of the time at a line that does almost nothing, such as `groups[key].append(item)` or `total += item.price`, in a loop over many objects. It may be waiting for memory.

## Don't use it when

- There are a few thousand records. The order hardly matters then, and the objects cost less than a millisecond.
- Several steps need the records, and a class makes them easier to understand. Reading into objects once is fine. Going through them in a new order many times isn't.
- You can use a dataframe or a database, and let it do the sum.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records | `records in the order they were made` | 13.5 µs ±14%, baseline | 9.88 µs ±12%, baseline | 16 µs ±4%, baseline |
| 1,000 records | `the same records, shuffled` | 15.6 µs ±24%, within noise | 9.66 µs ±15%, within noise | 18.4 µs ±26%, within noise |
| 1,000 records | `a list with only the numbers` | 12.7 µs ±20%, within noise | 7.93 µs ±13%, within noise | 15.3 µs ±23%, within noise |
| 100,000 records | `records in the order they were made` | 1.38 ms ±8%, baseline | 1.26 ms ±17%, baseline | 1.75 ms ±20%, baseline |
| 100,000 records | `the same records, shuffled` | 3.18 ms ±34%, 2.31× slower | 2.86 ms ±28%, 2.27× slower | 4.01 ms ±16%, 2.29× slower |
| 100,000 records | `a list with only the numbers` | 1.15 ms ±6%, 1.20× faster | 786 µs ±6%, 1.60× faster | 1.43 ms ±10%, within noise |
| total by user, 1,000 records | `an object for each, grouped, then added up` | 152 µs ±21%, baseline | 151 µs ±27%, baseline | 213 µs ±21%, baseline |
| total by user, 1,000 records | `the same with gc.disable()` | 149 µs ±23%, within noise | 158 µs ±24%, within noise | 172 µs ±2%, within noise |
| total by user, 1,000 records | `added up while reading` | 49.5 µs ±30%, 3.07× faster | 56.9 µs ±14%, 2.66× faster | 56.4 µs ±14%, 3.77× faster |
| total by user, 100,000 records | `an object for each, grouped, then added up` | 78.6 ms ±23%, baseline | 79.6 ms ±24%, baseline | 120 ms ±16%, baseline |
| total by user, 100,000 records | `the same with gc.disable()` | 58 ms ±9%, within noise | 52.4 ms ±17%, within noise | 75.5 ms ±9%, 1.59× faster |
| total by user, 100,000 records | `added up while reading` | 8.21 ms ±6%, 9.57× faster | 12.8 ms ±23%, 6.20× faster | 11.9 ms ±4%, 10.10× faster |
| 1,000,000 records | `records in the order they were made` | 20 ms ±7%, baseline | 17 ms ±8%, baseline | 32.5 ms ±6%, baseline |
| 1,000,000 records | `the same records, shuffled` | 138 ms ±18%, 6.91× slower | 93.4 ms ±5%, 5.48× slower | 162 ms ±30%, 4.98× slower |
| 1,000,000 records | `a list with only the numbers` | 15.6 ms ±9%, 1.29× faster | 11.5 ms ±6%, 1.48× faster | 23.6 ms ±17%, 1.38× faster |

The rows are ready-made tuples here. In a real program that parses text first, the gain is smaller: in the [case study](../../../case-studies/daily-report/README.md), the same step made the whole report 1.15× faster. "The steps" run without the garbage collector.

The records are dataclasses with `slots=True` and three fields. This machine has 2 MiB of second-level cache for each core and 260 MiB of third-level cache, shared with other virtual machines. On a machine with less, the effect starts earlier.

## Sources

- [The case study](../../../case-studies/daily-report/README.md) where this was the last step

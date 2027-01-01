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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 3 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records | `records in the order they were made` | 11.9 µs ±1%, baseline | 7.74 µs ±3%, baseline | 14.3 µs ±3%, baseline |
| 1,000 records | `the same records, shuffled` | 12.2 µs ±1%, 1.03× slower | 7.65 µs ±1%, within noise | 14.7 µs ±1%, within noise |
| 100,000 records | `records in the order they were made` | 1.21 ms ±1%, baseline | 820 µs ±1%, baseline | 1.48 ms ±0%, baseline |
| 100,000 records | `the same records, shuffled` | 2.59 ms ±2%, 2.13× slower | 1.93 ms ±2%, 2.36× slower | 3.22 ms ±2%, 2.18× slower |
| total by user, 1,000 records | `an object for each, grouped, then added up` | 119 µs ±1%, baseline | 113 µs ±1%, baseline | 155 µs ±0%, baseline |
| total by user, 1,000 records | `the same with gc.disable()` | 120 µs ±1%, within noise | 113 µs ±1%, within noise | 156 µs ±0%, within noise |
| total by user, 1,000 records | `added up while reading` | 36 µs ±1%, 3.32× faster | 45.6 µs ±0%, 2.47× faster | 44.1 µs ±1%, 3.51× faster |
| total by user, 100,000 records | `an object for each, grouped, then added up` | 39.9 ms ±11%, baseline | 39.9 ms ±8%, baseline | 31.7 ms ±8%, baseline |
| total by user, 100,000 records | `the same with gc.disable()` | 26.1 ms ±1%, 1.53× faster | 25.6 ms ±3%, 1.56× faster | 29.6 ms ±2%, within noise |
| total by user, 100,000 records | `added up while reading` | 7.45 ms ±1%, 5.35× faster | 7.83 ms ±1%, 5.09× faster | 8.7 ms ±1%, 3.65× faster |
| the steps, 1,000 records | `make the objects` | 63.9 µs ±1%, baseline | 62.4 µs ±7%, baseline | 89.5 µs ±1%, baseline |
| the steps, 1,000 records | `group them and add up` | 52.2 µs ±2%, 1.23× faster | 48.9 µs ±1%, 1.28× faster | 64 µs ±1%, 1.40× faster |
| the steps, 100,000 records | `make the objects` | 7.5 ms ±1%, baseline | 7.08 ms ±1%, baseline | 10.3 ms ±1%, baseline |
| the steps, 100,000 records | `group them and add up` | 12.4 ms ±2%, 1.66× slower | 11.4 ms ±2%, 1.61× slower | 14.1 ms ±3%, 1.38× slower |
| 1,000,000 records | `records in the order they were made` | 13 ms ±2%, baseline | 9.51 ms ±3%, baseline | 17.3 ms ±4%, baseline |
| 1,000,000 records | `the same records, shuffled` | 40 ms ±16%, 3.08× slower | 28.7 ms ±5%, 3.02× slower | 58.1 ms ±22%, 3.37× slower |

The rows are ready-made tuples here. In a real program that parses text first, the gain is smaller: in the [case study](../../../case-studies/daily-report/README.md), the same step made the whole report 1.15× faster. "The steps" run without the garbage collector.

The records are dataclasses with `slots=True` and three fields. This machine has 2 MiB of second-level cache for each core and 260 MiB of third-level cache, shared with other virtual machines. On a machine with less, the effect starts earlier.

## Sources

- [The case study](../../../case-studies/daily-report/README.md) where this was the last step

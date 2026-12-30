# Don't make an object for each row if you only need totals

Adding up waiting times by user for 100,000 records was 7.00× faster in the loop that reads them than by first making an object for each record, grouping the objects, and then going through the groups.

Part of that is the work of making the objects. The other part is where they lie in memory. A loop over a million records took 6.28× as long when the same records were visited in random order, with exactly the same Python code. For 1,000 records the order made next to no difference, because they fit into the processor's cache.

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

New objects lie next to each other in the order they are made, so a loop in that order reads the memory from front to back, which processors are good at. Sorting or grouping the objects doesn't move them. It only makes a list of addresses in another order, and every step of the next loop may have to wait for the main memory.

If you do need the objects, go through them in the order they were made, or sort the plain rows before you turn them into objects.

## Use it when

- A program reads hundreds of thousands of rows and reports counts, sums or groups.
- A profile shows much of the time at a line that does almost nothing, such as `groups[key].append(item)` or `total += item.price`, in a loop over many objects. It may be waiting for memory.

## Don't use it when

- There are a few thousand records. The order hardly matters then, and the objects cost less than a millisecond.
- Several steps need the records, and a class makes them easier to understand. Reading into objects once is fine. Going through them in a new order many times isn't.
- You can use a database or a dataframe, which store columns together.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 records | `records in the order they were made` | 12.7 µs ±1%, baseline | 8.78 µs ±2%, baseline | 15.6 µs ±4%, baseline |
| 1,000 records | `the same records, shuffled` | 13.2 µs ±2%, 1.04× slower | 8.99 µs ±11%, within noise | 27 µs ±18%, 1.73× slower |
| 1,000 records | `a list with only the numbers` | 12.3 µs ±26%, within noise | 8.92 µs ±30%, within noise | 13.1 µs ±2%, 1.19× faster |
| 100,000 records | `records in the order they were made` | 1.31 ms ±1%, baseline | 1.08 ms ±22%, baseline | 1.66 ms ±7%, baseline |
| 100,000 records | `the same records, shuffled` | 2.91 ms ±7%, 2.22× slower | 2.45 ms ±32%, 2.27× slower | 5.1 ms ±59%, 3.07× slower |
| 100,000 records | `a list with only the numbers` | 1.12 ms ±3%, 1.17× faster | 796 µs ±21%, within noise | 1.34 ms ±1%, 1.24× faster |
| total by user, 1,000 records | `an object for each, grouped, then added up` | 128 µs ±2%, baseline | 129 µs ±9%, baseline | 201 µs ±36%, baseline |
| total by user, 1,000 records | `added up while reading` | 38 µs ±2%, 3.38× faster | 57.7 µs ±14%, 2.23× faster | 52.6 µs ±17%, 3.82× faster |
| total by user, 100,000 records | `an object for each, grouped, then added up` | 72.6 ms ±23%, baseline | 84 ms ±26%, baseline | 108 ms ±31%, baseline |
| total by user, 100,000 records | `added up while reading` | 10.4 ms ±34%, 7.00× faster | 11.1 ms ±6%, 7.57× faster | 13.8 ms ±27%, 7.79× faster |
| 1,000,000 records | `records in the order they were made` | 19.1 ms ±3%, baseline | 20.4 ms ±10%, baseline | 33.3 ms ±4%, baseline |
| 1,000,000 records | `the same records, shuffled` | 120 ms ±3%, 6.28× slower | 127 ms ±24%, 6.24× slower | 139 ms ±6%, 4.18× slower |
| 1,000,000 records | `a list with only the numbers` | 13.5 ms ±3%, 1.41× faster | 12.1 ms ±6%, 1.68× faster | 18.2 ms ±4%, 1.83× faster |

The records are dataclasses with `slots=True` and three fields. This machine has 2 MiB of second-level cache for each core and 260 MiB of third-level cache, shared with other virtual machines. On a machine with less, the effect starts earlier.

## Sources

- [The case study](../../../case-studies/daily-report/README.md) where this was the last step

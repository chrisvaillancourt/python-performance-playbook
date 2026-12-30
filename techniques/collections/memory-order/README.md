# Don't make an object for each row if you only need totals

Adding up waiting times by user for 100,000 records was 9.55× faster in the loop that reads them than by first making an object for each record, grouping the objects, and then going through the groups.

Three things add up there. Making the objects is work. The garbage collector looks through them again and again: without it, the slow version was 1.38× faster. And the objects are visited in another order than they lie in memory. That alone can cost a lot. A loop over a million records took 7.03× as long when the same records were visited in random order, with exactly the same Python code. For 1,000 records, which fit into the processor's cache, the order made next to no difference on the default build.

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

If you do need the objects, go through them in the order they were made where you can.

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
| 1,000 records | `records in the order they were made` | 13.6 µs ±11%, baseline | 10.8 µs ±25%, baseline | 19.4 µs ±28%, baseline |
| 1,000 records | `the same records, shuffled` | 13.3 µs ±3%, within noise | 11.5 µs ±25%, within noise | 19.5 µs ±22%, within noise |
| 1,000 records | `a list with only the numbers` | 12.5 µs ±27%, within noise | 7.4 µs ±4%, 1.46× faster | 15.9 µs ±31%, within noise |
| 100,000 records | `records in the order they were made` | 1.53 ms ±18%, baseline | 1.07 ms ±20%, baseline | 1.74 ms ±17%, baseline |
| 100,000 records | `the same records, shuffled` | 2.94 ms ±4%, 1.92× slower | 2.58 ms ±34%, 2.41× slower | 11.1 ms ±77%, 6.40× slower |
| 100,000 records | `a list with only the numbers` | 1.21 ms ±22%, within noise | 767 µs ±15%, within noise | 1.56 ms ±25%, within noise |
| total by user, 1,000 records | `an object for each, grouped, then added up` | 132 µs ±6%, baseline | 123 µs ±3%, baseline | 207 µs ±15%, baseline |
| total by user, 1,000 records | `the same with gc.disable()` | 130 µs ±1%, within noise | 201 µs ±24%, 1.63× slower | 245 µs ±18%, within noise |
| total by user, 1,000 records | `added up while reading` | 37.5 µs ±1%, 3.51× faster | 55.6 µs ±23%, 2.22× faster | 58.2 µs ±22%, 3.55× faster |
| total by user, 100,000 records | `an object for each, grouped, then added up` | 73.8 ms ±20%, baseline | 80.7 ms ±26%, baseline | 127 ms ±18%, baseline |
| total by user, 100,000 records | `the same with gc.disable()` | 53.4 ms ±5%, 1.38× faster | 62.5 ms ±29%, within noise | 85.3 ms ±9%, 1.49× faster |
| total by user, 100,000 records | `added up while reading` | 7.73 ms ±4%, 9.55× faster | 16.7 ms ±39%, 4.82× faster | 17.1 ms ±23%, 7.43× faster |
| 1,000,000 records | `records in the order they were made` | 20.1 ms ±15%, baseline | 18.7 ms ±7%, baseline | 34.9 ms ±8%, baseline |
| 1,000,000 records | `the same records, shuffled` | 141 ms ±30%, 7.03× slower | 97 ms ±12%, 5.17× slower | 217 ms ±21%, 6.23× slower |
| 1,000,000 records | `a list with only the numbers` | 14.3 ms ±14%, 1.40× faster | 13.3 ms ±14%, 1.41× faster | 22.1 ms ±13%, 1.58× faster |

The rows are ready-made tuples here. In a real program that parses text first, the gain is smaller: in the [case study](../../../case-studies/daily-report/README.md), the same step made the whole report 1.15× faster. An earlier run of this table gave 7.00× in place of 9.55×, and 6.28× in place of 7.03×.

The records are dataclasses with `slots=True` and three fields. This machine has 2 MiB of second-level cache for each core and 260 MiB of third-level cache, shared with other virtual machines. On a machine with less, the effect starts earlier.

## Sources

- [The case study](../../../case-studies/daily-report/README.md) where this was the last step

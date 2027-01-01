# Ratios that moved between two runs

The corrected notes were measured twice in cloud sessions, a while apart or on different machines of the same kind. 79% of 1,592 ratios agreed within 10%, 95% within 25% and 99% within 50%. In 60 cases the two runs disagree about the direction, but never with both of them clear of the noise. This list shows, for each note, the ratios that differ by more than 10%.

## bytes/binary-records

In the note: the run of 2027-01-01T03:26Z, 10 of 39 timings noisy.

Other run (2027-01-01T02:32Z, 31 noisy): 12 of 24 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 5,000 records to tuples | `RECORD.iter_unpack(data)` | 1.60× faster | 1.95× faster |
| default | add up a field, 10 records | `np.frombuffer(data, layout)["value"].sum()` | 1.78× slower | 2.80× slower |
| default | add up a field, 5,000 records | `np.frombuffer(data, layout)["value"].sum()` | 64.26× faster | 58.01× faster |
| default | add up 5,000 doubles | `array("d", data)` | 2.84× faster | 3.21× faster |
| default | add up 5,000 doubles | `np.frombuffer(data).sum()` | 48.89× faster | 36.65× faster |
| default + JIT | 5,000 records to tuples | `RECORD.unpack_from(data, start)` | 1.23× faster | 1.53× faster |
| default + JIT | 5,000 records to tuples | `RECORD.iter_unpack(data)` | 1.72× faster | 2.05× faster |
| default + JIT | add up a field, 10 records | `np.frombuffer(data, layout)["value"].sum()` | 2.14× slower | 1.59× slower |
| default + JIT | add up a field, 5,000 records | `np.frombuffer(data, layout)["value"].sum()` | 65.43× faster | 55.81× faster |
| default + JIT | add up 5,000 doubles | `memoryview(data).cast("d")` | 2.44× faster | 2.07× faster |
| default + JIT | add up 5,000 doubles | `np.frombuffer(data).sum()` | 46.76× faster | 41.26× faster |
| free-threaded | add up a field, 100 records | `np.frombuffer(data, layout)["value"].sum()` | 4.45× faster | 5.63× faster |

## bytes/memoryview-slices

In the note: the run of 2027-01-01T02:31Z, 1 of 42 timings noisy.

Other run (2027-01-01T04:38Z, 4 noisy): 19 of 21 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default + JIT | cut 4 KiB pieces | `memoryview` | 1.86× faster | 1.66× faster |
| default + JIT | cut 64 KiB pieces | `memoryview` | 36.63× faster | 33.22× faster |

## bytes/take-bytes

In the note: the run of 2027-01-01T02:30Z, 0 of 36 timings noisy.

Other run (2027-01-01T04:37Z, 0 noisy): all 27 ratios are within 10%.

## bytes/text-encodings

In the note: the run of 2027-01-01T02:30Z, 19 of 45 timings noisy.

Other run (2027-01-01T03:25Z, 23 noisy): 17 of 30 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default |  | `base64.b64encode` | 2.68× faster | 2.39× faster |
| default |  | `base64.b64encode(data).decode()` | 2.48× faster | 2.02× faster |
| default |  | `base64.b64decode` | 2.00× faster | 1.64× faster |
| default |  | `pybase64.b64encode, 32 bytes` | 1.01× slower | 1.12× faster |
| default |  | `base64.b32decode` | 152.31× faster | 119.15× faster |
| default |  | `base64.b85encode` | 59.21× faster | 44.85× faster |
| default |  | `base64.b85decode` | 44.42× faster | 35.88× faster |
| default |  | `bytes.hex` | 6.39× faster | 5.51× faster |
| free-threaded |  | `pybase64.b64encode, 32 bytes` | 1.30× slower | 1.50× slower |
| free-threaded |  | `base64.b32encode` | 125.98× faster | 114.15× faster |
| free-threaded |  | `base64.b32decode` | 141.82× faster | 124.45× faster |
| free-threaded |  | `base64.b85encode` | 58.36× faster | 44.18× faster |
| free-threaded |  | `base64.b85decode` | 43.80× faster | 33.74× faster |

## collections/aggregation

In the note: the run of 2027-01-01T03:29Z, 26 of 39 timings noisy.

Other run (2027-01-01T02:32Z, 30 noisy): 19 of 27 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | is any negative? (none is) | `any(x < 0 for x in xs)` | 1.51× slower | 1.32× slower |
| default | is any negative? (none is) | `min(xs, default=0) < 0` | 1.91× faster | 2.22× faster |
| default + JIT | add them up | `sum(xs)` | 2.07× faster | 2.37× faster |
| default + JIT | is any negative? (none is) | `min(xs, default=0) < 0` | 1.45× faster | 1.62× faster |
| default + JIT | is any negative? (number 1,001 is) | `min(xs, default=0) < 0` | 6.25× slower | 4.82× slower |
| free-threaded | add them up | `sum(xs)` | 3.21× faster | 2.84× faster |
| free-threaded | is any negative? (none is) | `any(x < 0 for x in xs)` | 1.42× slower | 1.61× slower |
| free-threaded | sum of squares | `sum(x * x for x in xs)` | 1.07× slower | 1.12× faster |

## collections/batches-and-pairs

In the note: the run of 2027-01-01T03:25Z, 2 of 30 timings noisy.

Other run (2027-01-01T02:35Z, 29 noisy): 5 of 18 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | batches of 1,000 from a list | `batched(xs, n)` | 2.10× slower | 2.58× slower |
| default | batches of 1,000 from a generator | `batched(rows, n)` | 1.13× faster | 1.49× faster |
| default | neighboring pairs | `zip(xs, xs[1:])` | 1.07× faster | 1.19× slower |
| default | neighboring pairs | `pairwise(xs)` | 1.29× faster | 1.05× slower |
| default | neighboring pairs | `map(operator.sub, xs[1:], xs)` | 1.40× faster | 1.25× faster |
| default + JIT | batches of 1,000 from a list | `batched(xs, n)` | 2.29× slower | 2.69× slower |
| default + JIT | neighboring pairs | `zip(xs, xs[1:])` | 1.01× slower | 1.15× faster |
| default + JIT | neighboring pairs | `pairwise(xs)` | 1.15× faster | 1.32× faster |
| default + JIT | neighboring pairs | `map(operator.sub, xs[1:], xs)` | 1.13× faster | 1.40× faster |
| free-threaded | batches of 1,000 from a list | `batched(xs, n)` | 1.84× slower | 1.62× slower |
| free-threaded | batches of 1,000 from a generator | `batched(rows, n)` | 1.21× faster | 1.38× faster |
| free-threaded | neighboring pairs | `zip(xs, xs[1:])` | 1.21× faster | 1.09× faster |
| free-threaded | neighboring pairs | `pairwise(xs)` | 1.26× faster | 1.09× faster |

## collections/compact-numbers

In the note: the run of 2027-01-01T02:35Z, 3 of 45 timings noisy.

Other run (2027-01-01T04:46Z, 2 noisy): all 24 ratios are within 10%.

## collections/flatten

In the note: the run of 2027-01-01T02:35Z, 0 of 45 timings noisy.

Other run (2027-01-01T04:43Z, 8 noisy): all 33 ratios are within 10%.

## collections/frozendict

In the note: the run of 2027-01-01T02:35Z, 18 of 30 timings noisy.

Other run (2027-01-01T03:33Z, 21 noisy): 8 of 21 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | look up a cached result | `frozenset(d.items())` | 1.08× faster | 1.27× faster |
| default | look up a cached result | `frozendict(d)` | 2.04× faster | 2.41× faster |
| default | look up a cached result | `a frozendict you kept, the same object` | 19.13× faster | 21.28× faster |
| default | 1,000 reads | `frozendict` | 1.11× slower | 1.09× faster |
| default | defensive copy | `frozendict(fd)` | 1.94× faster | 2.42× faster |
| default + JIT | look up a cached result | `frozenset(d.items())` | 1.48× faster | 1.17× faster |
| default + JIT | look up a cached result | `frozendict(d)` | 2.78× faster | 2.02× faster |
| default + JIT | look up a cached result | `a frozendict you kept, equal to the key` | 6.62× faster | 5.29× faster |
| default + JIT | look up a cached result | `a frozendict you kept, the same object` | 30.22× faster | 22.28× faster |
| default + JIT | 1,000 reads | `MappingProxyType` | 1.17× faster | 1.32× faster |
| default + JIT | defensive copy | `frozendict(fd)` | 2.11× faster | 2.46× faster |
| free-threaded | look up a cached result | `a frozendict you kept, equal to the key` | 4.42× faster | 4.95× faster |
| free-threaded | defensive copy | `frozendict(fd)` | 2.30× faster | 2.63× faster |

## collections/generators

In the note: the run of 2027-01-01T02:39Z, 2 of 30 timings noisy.

Other run (2027-01-01T04:47Z, 15 noisy): all 15 ratios are within 10%.

## collections/grouping

In the note: the run of 2027-01-01T02:44Z, 2 of 42 timings noisy.

Other run (2027-01-01T04:38Z, 3 noisy): all 27 ratios are within 10%.

## collections/key-types

In the note: the run of 2027-01-01T02:35Z, 2 of 33 timings noisy.

Other run (2027-01-01T04:42Z, 0 noisy): all 24 ratios are within 10%.

## collections/membership

In the note: the run of 2027-01-01T05:50Z, 6 of 42 timings noisy.

Other run (2027-01-01T05:30Z, 16 noisy): 20 of 21 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| free-threaded | 2 strings | `set` | 1.44× faster | 1.31× faster |

## collections/memory-order

In the note: the run of 2027-01-01T02:42Z, 3 of 48 timings noisy.

Other run (2027-01-01T04:56Z, 34 noisy): 16 of 27 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | total by user, 100,000 records | `the same with gc.disable()` | 1.53× faster | 1.18× faster |
| default | total by user, 100,000 records | `added up while reading` | 5.35× faster | 7.60× faster |
| default | 1,000,000 records | `the same records, shuffled` | 3.08× slower | 5.93× slower |
| default + JIT | 1,000 records | `the same records, shuffled` | 1.01× faster | 1.14× slower |
| default + JIT | 100,000 records | `the same records, shuffled` | 2.36× slower | 2.04× slower |
| default + JIT | total by user, 100,000 records | `the same with gc.disable()` | 1.56× faster | 1.19× faster |
| default + JIT | total by user, 100,000 records | `added up while reading` | 5.09× faster | 5.90× faster |
| default + JIT | 1,000,000 records | `the same records, shuffled` | 3.02× slower | 5.04× slower |
| free-threaded | total by user, 100,000 records | `the same with gc.disable()` | 1.07× faster | 1.08× slower |
| free-threaded | total by user, 100,000 records | `added up while reading` | 3.65× faster | 4.24× faster |
| free-threaded | 1,000,000 records | `the same records, shuffled` | 3.37× slower | 4.36× slower |

## collections/missing-keys

In the note: the run of 2027-01-01T05:37Z, 2 of 27 timings noisy.

Other run (2027-01-01T05:59Z, 3 noisy): all 18 ratios are within 10%.

## collections/queues

In the note: the run of 2027-01-01T03:35Z, 9 of 24 timings noisy.

Other run (2027-01-01T02:33Z, 17 noisy): 4 of 12 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 10 items waiting | `deque, popleft()` | 1.02× faster | 1.13× slower |
| default | 1,000 items waiting | `deque, popleft()` | 2.45× faster | 2.73× faster |
| default | 10,000 items waiting | `deque, popleft()` | 64.23× faster | 49.61× faster |
| default | breadth-first search of 10,000 nodes | `for node in nodes, which grows` | 1.86× faster | 1.28× faster |
| default + JIT | 10,000 items waiting | `deque, popleft()` | 99.76× faster | 84.54× faster |
| default + JIT | breadth-first search of 10,000 nodes | `for node in nodes, which grows` | 1.71× faster | 2.27× faster |
| free-threaded | 10,000 items waiting | `deque, popleft()` | 34.08× faster | 30.10× faster |
| free-threaded | breadth-first search of 10,000 nodes | `for node in nodes, which grows` | 1.66× faster | 1.35× faster |

## collections/set-operations

In the note: the run of 2027-01-01T03:39Z, 16 of 36 timings noisy.

Other run (2027-01-01T02:39Z, 28 noisy): 11 of 18 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | members in both sets | `a & b` | 1.53× faster | 1.79× faster |
| default | any overlap, when there is none | `not b.isdisjoint(a)` | 1.97× faster | 1.58× faster |
| default | missing keys, 1% of 10,000 | `old.keys() - new.keys()` | 1.14× slower | 1.00× slower |
| default | missing keys, 5 of 10, new has 100,000 | `old.keys() - new.keys()` | 4136.56× slower | 4762.22× slower |
| default | changed items, 1% of 10,000 | `dict(new.items() - old.items())` | 1.89× slower | 1.62× slower |
| default + JIT | missing keys, half of 10,000 | `old.keys() - new.keys()` | 1.05× faster | 1.37× faster |
| default + JIT | missing keys, 1% of 10,000 | `old.keys() - new.keys()` | 1.47× slower | 1.32× slower |

## collections/sort-keys

In the note: the run of 2027-01-01T02:37Z, 0 of 24 timings noisy.

Other run (2027-01-01T04:48Z, 2 noisy): all 15 ratios are within 10%.

## collections/sorted-lists

In the note: the run of 2027-01-01T05:54Z, 5 of 33 timings noisy.

Other run (2027-01-01T05:34Z, 20 noisy): 13 of 21 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | add 100, then remove them, 1,000,000 items | `SortedList.add(), remove()` | 112.60× faster | 98.28× faster |
| default + JIT | find 1,000 positions | `numbers.index(value)` | 2.73× faster | 2.22× faster |
| default + JIT | find 1,000 positions | `SortedList.bisect_left(value)` | 257.11× faster | 287.07× faster |
| default + JIT | add 100, then remove them, 10,000 items | `SortedList.add(), remove()` | 1.94× faster | 1.73× faster |
| default + JIT | add 100, then remove them, 1,000,000 items | `SortedList.add(), remove()` | 128.45× faster | 112.50× faster |
| free-threaded | find 1,000 positions | `numbers.index(value)` | 3.58× faster | 2.84× faster |
| free-threaded | add 100 numbers | `insort()` | 20.50× faster | 17.64× faster |
| free-threaded | add 100, then remove them, 1,000,000 items | `SortedList.add(), remove()` | 110.45× faster | 91.33× faster |

## collections/top-k

In the note: the run of 2027-01-01T05:25Z, 2 of 48 timings noisy.

Other run (2027-01-01T05:45Z, 5 noisy): 23 of 24 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | largest 10 of 1,000 | `heapq.nlargest(k, xs)` | 4.01× faster | 3.64× faster |

## concurrency/eager-tasks

In the note: the run of 2027-01-01T02:49Z, 3 of 48 timings noisy.

Other run (2027-01-01T04:47Z, 5 noisy): 37 of 39 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default + JIT | all have to wait | `TaskGroup` | 1.08× faster | 1.10× slower |
| free-threaded | none has to wait | `TaskGroup, eager_start=True` | 1.25× faster | 1.10× faster |

## concurrency/free-threaded-scaling

In the note: the run of 2027-01-01T05:18Z, 1 of 33 timings noisy.

Other run (2027-01-01T05:40Z, 1 noisy): all 24 ratios are within 10%.

## concurrency/large-arguments

In the note: the run of 2027-01-01T05:26Z, 0 of 57 timings noisy.

Other run (2027-01-01T05:48Z, 3 noisy): 39 of 45 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 16 MiB, the worker reads one byte | `process, new SharedMemory` | 1.67× faster | 2.07× faster |
| default | 16 MiB, the worker reads it all | `process, new SharedMemory` | 1.18× faster | 1.05× faster |
| default | 16 MiB, the worker reads it all | `interpreter, memoryview` | 6.12× faster | 5.00× faster |
| default | 16 MiB, the worker reads it all | `thread, bytes` | 6.22× faster | 5.11× faster |
| default + JIT | 16 MiB, the worker reads it all | `interpreter, memoryview` | 5.04× faster | 6.35× faster |
| default + JIT | 16 MiB, the worker reads it all | `thread, bytes` | 5.06× faster | 6.48× faster |

## concurrency/shared-iterators

In the note: the run of 2027-01-01T02:40Z, 1 of 30 timings noisy.

Other run (2027-01-01T04:58Z, 4 noisy): 18 of 24 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 20,000 items, no work, batches of 200 | `serialize_iterator` | 3.60× slower | 3.97× slower |
| default | 20,000 items, no work, batches of 200 | `serialize_iterator over batches` | 1.72× slower | 1.94× slower |
| default + JIT | 20,000 items, no work, batches of 200 | `iterator class with a lock` | 2.98× slower | 3.29× slower |
| default + JIT | 2,000 items, about 5 µs of work, batches of 20 | `executor.map over batches` | 1.58× slower | 1.85× slower |
| free-threaded | 2,000 items, about 5 µs of work, batches of 20 | `serialize_iterator` | 2.28× faster | 1.99× faster |
| free-threaded | 2,000 items, about 5 µs of work, batches of 20 | `serialize_iterator over batches` | 3.42× faster | 2.27× faster |

## concurrency/shared-state

In the note: the run of 2027-01-01T02:44Z, 0 of 36 timings noisy.

Other run (2027-01-01T05:00Z, 3 noisy): 22 of 27 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| free-threaded | count steps | `4 threads, lock for each step` | 2.30× slower | 2.62× slower |
| free-threaded | count steps | `4 threads, count locally and add once` | 11.42× faster | 7.99× faster |
| free-threaded | read 10 objects | `4 threads, the same objects` | 13.43× slower | 9.33× slower |
| free-threaded | read 10 objects | `4 threads, each makes its copy` | 1.89× faster | 1.69× faster |
| free-threaded | append results | `4 threads, a list for each` | 1.45× faster | 1.29× faster |

## concurrency/sharing-objects

In the note: the run of 2027-01-01T03:12Z, 7 of 32 timings noisy.

Other run (2027-01-01T04:22Z, 8 noisy): 18 of 22 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| free-threaded | read floats from a dict | `4 threads, a copy of the dict in each` | 3.34× slower | 3.96× slower |
| free-threaded | read floats from a dict | `4 threads, json.loads in each` | 2.14× faster | 2.59× faster |
| free-threaded | look up a name in a dict | `4 threads` | 3.02× slower | 3.34× slower |
| free-threaded | look up a name in a dict | `4 threads, keys interned` | 2.91× faster | 2.56× faster |

## concurrency/simple-queue

In the note: the run of 2027-01-01T02:51Z, 0 of 21 timings noisy.

Other run (2027-01-01T05:02Z, 2 noisy): 7 of 12 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | two threads, 10,000 items | `queue.Queue, 100 items in each put` | 10.37× faster | 11.82× faster |
| default | two threads, 1,000 questions and answers | `queue.SimpleQueue` | 1.31× faster | 1.93× faster |
| free-threaded | two threads, 10,000 items | `queue.SimpleQueue` | 8.85× faster | 9.93× faster |
| free-threaded | two threads, 10,000 items | `queue.Queue, 100 items in each put` | 24.32× faster | 27.12× faster |
| free-threaded | two threads, 1,000 questions and answers | `queue.SimpleQueue` | 2.37× slower | 2.06× slower |

## concurrency/worker-pools

In the note: the run of 2027-01-01T04:53Z, 22 of 51 timings noisy.

Other run (2027-01-01T03:50Z, 32 noisy): 21 of 42 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 1,000 tasks of about 20 µs | `ThreadPoolExecutor, batched` | 1.06× slower | 1.20× slower |
| default | 1,000 tasks of about 20 µs | `InterpreterPoolExecutor, batched` | 3.26× faster | 2.33× faster |
| default | 160 tasks of about 0.25 ms | `ThreadPoolExecutor` | 1.15× slower | 1.38× slower |
| default | 160 tasks of about 0.25 ms | `InterpreterPoolExecutor` | 2.20× faster | 1.62× faster |
| default | 160 tasks of about 0.25 ms | `ProcessPoolExecutor` | 1.39× faster | 1.12× faster |
| default | 160 tasks of about 0.25 ms | `InterpreterPoolExecutor, batched` | 3.05× faster | 2.30× faster |
| default | 160 tasks of about 0.25 ms | `ProcessPoolExecutor, chunksize=` | 2.48× faster | 2.13× faster |
| default | 16 tasks of about 5 ms | `ThreadPoolExecutor` | 1.05× slower | 1.19× slower |
| default | 16 tasks of about 5 ms | `InterpreterPoolExecutor` | 3.46× faster | 2.07× faster |
| default | 16 tasks of about 5 ms | `ProcessPoolExecutor` | 3.10× faster | 2.16× faster |
| default + JIT | 1,000 tasks of about 20 µs | `InterpreterPoolExecutor, batched` | 2.26× faster | 1.99× faster |
| default + JIT | 160 tasks of about 0.25 ms | `InterpreterPoolExecutor` | 1.96× faster | 1.70× faster |
| default + JIT | 160 tasks of about 0.25 ms | `InterpreterPoolExecutor, batched` | 2.82× faster | 2.27× faster |
| free-threaded | 1,000 tasks of about 20 µs | `ProcessPoolExecutor` | 1.75× slower | 2.01× slower |
| free-threaded | 1,000 tasks of about 20 µs | `InterpreterPoolExecutor, batched` | 2.84× faster | 3.16× faster |
| free-threaded | 160 tasks of about 0.25 ms | `ThreadPoolExecutor` | 3.23× faster | 2.69× faster |
| free-threaded | 160 tasks of about 0.25 ms | `InterpreterPoolExecutor, batched` | 2.75× faster | 2.19× faster |
| free-threaded | 160 tasks of about 0.25 ms | `ProcessPoolExecutor, chunksize=` | 2.63× faster | 2.18× faster |
| free-threaded | 16 tasks of about 5 ms | `ThreadPoolExecutor` | 3.27× faster | 2.28× faster |
| free-threaded | 16 tasks of about 5 ms | `InterpreterPoolExecutor` | 3.43× faster | 2.36× faster |
| free-threaded | 16 tasks of about 5 ms | `ProcessPoolExecutor` | 2.94× faster | 2.54× faster |

## functions/cache

In the note: the run of 2027-01-01T03:40Z, 4 of 39 timings noisy.

Other run (2027-01-01T02:41Z, 16 noisy): 17 of 24 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | `x * x + 1`, all hits | `@cache` | 1.32× slower | 1.08× faster |
| default | ten-step loop, all misses | `@cache` | 1.21× slower | 1.01× slower |
| default + JIT | ten-step loop, all hits | `@cache` | 4.11× faster | 4.92× faster |
| default + JIT | ten-step loop, all hits | `@lru_cache(maxsize=128)` | 4.03× faster | 4.78× faster |
| default + JIT | ten-step loop, hits in four threads | `a @cache for each thread` | 3.42× faster | 3.88× faster |
| free-threaded | ten-step loop, all misses | `@cache` | 1.22× slower | 1.52× slower |
| free-threaded | ten-step loop, hits in four threads | `one @cache for all threads` | 3.89× slower | 3.39× slower |

## functions/calls

In the note: the run of 2027-01-01T03:43Z, 1 of 30 timings noisy.

Other run (2027-01-01T02:44Z, 8 noisy): 22 of 24 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default + JIT | 1,000 calls | `wrapper with *args, **kwargs, positional` | 3.85× slower | 4.41× slower |
| free-threaded | add 1,000 clamped values | `pass the whole batch to a function` | 1.65× faster | 1.38× faster |

## functions/compile-one-loop

In the note: the run of 2027-01-01T05:27Z, 6 of 49 timings noisy.

Other run (2027-01-01T05:48Z, 9 noisy): all 40 ratios are within 10%.

## functions/context-managers

In the note: the run of 2027-01-01T02:45Z, 0 of 12 timings noisy.

Other run (2027-01-01T04:59Z, 0 noisy): all 9 ratios are within 10%.

## functions/dispatch

In the note: the run of 2027-01-01T05:41Z, 5 of 51 timings noisy.

Other run (2027-01-01T05:20Z, 26 noisy): 28 of 30 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default + JIT | six names, each with its own code | `HANDLERS[name](value)` | 1.33× slower | 1.51× slower |
| default + JIT | thirty names | `TABLE[name]` | 3.06× faster | 2.61× faster |

## functions/type-checks

In the note: the run of 2027-01-01T03:55Z, 6 of 51 timings noisy.

Other run (2027-01-01T02:57Z, 25 noisy): 27 of 33 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | three types, one function each | `match item: case Product()` | 3.52× faster | 2.94× faster |
| default | three types, one function each | `item.cost(), a method of each class` | 6.26× faster | 5.63× faster |
| default + JIT | protocol with attributes, all match | `hasattr for each member` | 42.98× faster | 49.21× faster |
| free-threaded | protocol with attributes, all match | `isinstance(item, Product), the class` | 106.36× faster | 125.94× faster |
| free-threaded | protocol with attributes, all match | `hasattr for each member` | 37.64× faster | 44.71× faster |
| free-threaded | three types, one function each | `if isinstance(...)` | 4.37× faster | 5.02× faster |

## interpreter/one-type-per-loop

In the note: the run of 2027-01-01T05:31Z, 4 of 30 timings noisy.

Other run (2027-01-01T05:51Z, 6 noisy): 22 of 24 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | read an attribute | `six classes` | 1.77× slower | 1.48× slower |
| default | multiply and add | `all int from the start` | 2.05× faster | 1.81× faster |

## interpreter/pause-gc

In the note: the run of 2027-01-01T03:59Z, 5 of 33 timings noisy.

Other run (2027-01-01T02:44Z, 26 noisy): 11 of 21 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | json.loads, 1,000 records | `gc.disable()` | 1.00× faster | 1.12× slower |
| default | json.loads, 1,000 records | `gc.disable(), then collect and freeze` | 1.18× slower | 1.05× faster |
| default | collect with 500,000 live lists | `after gc.freeze()` | 7.96× faster | 6.36× faster |
| default + JIT | build 50,000 records | `gc.disable()` | 1.94× faster | 2.20× faster |
| default + JIT | collect with 500,000 live lists | `after gc.freeze()` | 8.09× faster | 5.26× faster |
| free-threaded | build 50,000 records | `gc.disable()` | 3.17× faster | 3.60× faster |
| free-threaded | build 50,000 records | `gc.disable(), then collect and freeze` | 1.84× faster | 2.38× faster |
| free-threaded | json.loads, 50,000 records | `gc.disable(), then collect and freeze` | 1.12× faster | 1.01× slower |
| free-threaded | json.loads, 1,000 records | `gc.disable(), then collect and freeze` | 3.31× slower | 2.62× slower |
| free-threaded | collect with 500,000 live lists | `after gc.freeze()` | 1.79× faster | 2.66× faster |

## interpreter/stdlib-since-3.14

In the note: the run of 2027-01-01T02:48Z, 34 of 42 timings noisy.

Other run (2027-01-01T03:56Z, 34 noisy): 10 of 28 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default |  | `json.dumps(strings with a quote)` | 1.33× faster | 1.14× faster |
| default |  | `json.dumps(records)` | 1.23× faster | 1.46× faster |
| default |  | `json.loads(list of strings)` | 1.13× faster | 1.30× faster |
| default |  | `copy.deepcopy(records)` | 1.29× faster | 1.06× faster |
| default |  | `hash.hexdigest()` | 1.19× faster | 1.04× faster |
| default |  | `binascii.hexlify(64 KiB)` | 8.03× faster | 5.80× faster |
| default |  | `bytes.hex(64 KiB)` | 8.66× faster | 6.89× faster |
| default |  | `csv.Sniffer().sniff(text)` | 3.69× faster | 3.24× faster |
| free-threaded |  | `json.dumps(strings with a quote)` | 1.55× faster | 1.23× slower |
| free-threaded |  | `copy.deepcopy(records)` | 1.33× faster | 1.18× slower |
| free-threaded |  | `sorted(random integers)` | 1.05× faster | 1.19× slower |
| free-threaded |  | `hash.hexdigest()` | 1.18× faster | 1.25× slower |
| free-threaded |  | `binascii.hexlify(64 KiB)` | 7.71× faster | 5.54× faster |
| free-threaded |  | `bytes.hex(64 KiB)` | 9.53× faster | 5.16× faster |
| free-threaded |  | `for line in binary file` | 1.29× slower | 1.65× slower |
| free-threaded |  | `date.today()` | 5.17× faster | 3.72× faster |
| free-threaded |  | `partial(f, key=...)(key=...)` | 1.08× faster | 1.21× slower |
| free-threaded |  | `csv.Sniffer().sniff(text)` | 3.48× faster | 2.76× faster |

## io/csv-rows

In the note: the run of 2027-01-01T02:44Z, 5 of 15 timings noisy.

Other run (2027-01-01T03:58Z, 6 noisy): 6 of 9 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 4 columns | `csv.reader, column index from header` | 2.54× faster | 3.01× faster |
| default | 4 columns | `csv.reader, unpack each row` | 2.51× faster | 2.92× faster |
| free-threaded | 20 columns | `csv.reader, column index from header` | 1.66× faster | 2.30× faster |

## io/directories

In the note: the run of 2027-01-01T03:39Z, 1 of 45 timings noisy.

Other run (2027-01-01T02:49Z, 28 noisy): 29 of 33 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default + JIT | list the files of a folder | `os.scandir(), is_file(), Path()` | 2.85× faster | 2.56× faster |
| free-threaded | list the files of a folder | `Path.iterdir(), info.is_file()` | 2.00× faster | 1.81× faster |
| free-threaded | find *.txt, 1 file in 20 matches | `os.walk(), os.path.join()` | 2.25× faster | 2.04× faster |
| free-threaded | find *.txt, 1 file in 20 matches | `os.walk(), f-string` | 2.34× faster | 2.04× faster |

## io/disabled-logging

In the note: the run of 2027-01-01T02:52Z, 5 of 30 timings noisy.

Other run (2027-01-01T05:10Z, 6 noisy): 20 of 21 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| free-threaded | an integer | `if logger.isEnabledFor(DEBUG): ...` | 3.32× faster | 3.00× faster |

## io/pickle-buffers

In the note: the run of 2027-01-01T03:42Z, 4 of 24 timings noisy.

Other run (2027-01-01T02:50Z, 8 noisy): 3 of 15 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | only pickle and unpickle | `dumps(buffer_callback=), loads(buffers=)` | 2683.14× faster | 4306.76× faster |
| default | through a file | `dump(), load()` | 1.78× faster | 1.17× faster |
| default | through a file | `dumps(buffer_callback=), loads(buffers=)` | 1.78× faster | 1.15× faster |
| default | through a socket | `dump(), load() on makefile()` | 2.96× faster | 4.08× faster |
| default | through a socket | `dumps(buffer_callback=), loads(buffers=)` | 3.05× faster | 3.45× faster |
| default + JIT | only pickle and unpickle | `dumps(buffer_callback=), loads(buffers=)` | 2777.17× faster | 3718.84× faster |
| default + JIT | through a file | `dumps(buffer_callback=), loads(buffers=)` | 1.74× faster | 1.45× faster |
| default + JIT | through a socket | `dump(), load() on makefile()` | 2.44× faster | 4.27× faster |
| default + JIT | through a socket | `dumps(buffer_callback=), loads(buffers=)` | 2.53× faster | 3.62× faster |
| free-threaded | through a file | `dump(), load()` | 1.47× faster | 1.32× faster |
| free-threaded | through a file | `dumps(buffer_callback=), loads(buffers=)` | 1.73× faster | 1.49× faster |
| free-threaded | through a socket | `dump(), load() on makefile()` | 2.04× faster | 2.61× faster |

## io/read-lines

In the note: the run of 2027-01-01T03:45Z, 0 of 33 timings noisy.

Other run (2027-01-01T02:54Z, 9 noisy): all 21 ratios are within 10%.

## io/search-large-file

In the note: the run of 2027-01-01T04:24Z, 2 of 16 timings noisy.

Other run (2027-01-01T03:10Z, 4 noisy): 6 of 11 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | ten log words, such as ERROR | `mmap.find for each` | 2.31× faster | 2.09× faster |
| default | ten texts that start the same | `mmap, one pattern for all` | 2.74× faster | 3.51× faster |
| default | ten texts that start the same | `mmap, one pattern for all, google-re2` | 4.34× faster | 5.77× faster |
| default | ten texts that start with common letters | `mmap, one pattern for all` | 4.42× slower | 3.69× slower |
| default | ten texts that start with common letters | `mmap, one pattern for all, google-re2` | 1.72× faster | 2.12× faster |

## io/sqlite-inserts

In the note: the run of 2027-01-01T03:48Z, 0 of 18 timings noisy.

Other run (2027-01-01T02:54Z, 12 noisy): 10 of 12 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 500 rows | `execute() for each row, one commit` | 140.26× faster | 126.77× faster |
| default | 500 rows | `executemany(), one commit` | 147.66× faster | 131.61× faster |

## io/timestamps

In the note: the run of 2027-01-01T04:01Z, 14 of 30 timings noisy.

Other run (2027-01-01T02:52Z, 24 noisy): 12 of 18 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | parse 2026-12-30T12:00:00 | `datetime.fromisoformat(text)` | 37.99× faster | 46.86× faster |
| default | parse 30/Dec/2026:12:00:00 | `slices and int() for datetime()` | 9.35× faster | 8.28× faster |
| default | count by hour | `count (date, hour), then format` | 9.58× faster | 8.44× faster |
| default + JIT | count by hour | `count (date, hour), then format` | 10.18× faster | 11.83× faster |
| free-threaded | count by hour | `count (date, hour), then format` | 11.15× faster | 8.86× faster |
| free-threaded | count by hour | `count text[:13], without parsing` | 16.17× faster | 14.42× faster |

## io/zstandard

In the note: the run of 2027-01-01T02:56Z, 4 of 45 timings noisy.

Other run (2027-01-01T04:59Z, 1 noisy): all 36 ratios are within 10%.

## io/zstd-dictionaries

In the note: the run of 2027-01-01T04:26Z, 1 of 13 timings noisy.

Other run (2027-01-01T03:09Z, 10 noisy): 6 of 10 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | compress | `one ZstdCompressor(zstd_dict=d): 42% of the size` | 27.26× faster | 24.33× faster |
| default | compress | `all in one frame, no dictionary: 18% of the size` | 81.31× faster | 68.25× faster |
| default | decompress | `zstandard, one ZstdDecompressor(dict_data=d)` | 62.67× faster | 49.67× faster |
| default | decompress | `zstandard, one ZstdDecompressor, no dictionary` | 15.14× faster | 12.21× faster |

## numbers/decimal

In the note: the run of 2027-01-01T04:04Z, 8 of 42 timings noisy.

Other run (2027-01-01T02:57Z, 39 noisy): 21 of 27 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | read a price | `text to integer cents` | 1.76× slower | 2.07× slower |
| default + JIT | read, multiply, add, write the total | `integer cents` | 2.40× faster | 1.97× faster |
| default + JIT | multiply and add | `math.sumprod(Decimals, quantities)` | 1.09× faster | 1.28× faster |
| default + JIT | multiply and add | `float, rounded at the end` | 5.60× faster | 6.57× faster |
| free-threaded | multiply and add | `math.sumprod(Decimals, quantities)` | 1.17× faster | 1.04× faster |
| free-threaded | multiply and add | `float, rounded at the end` | 4.85× faster | 4.36× faster |

## numbers/math-functions

In the note: the run of 2027-01-01T04:06Z, 27 of 51 timings noisy.

Other run (2027-01-01T02:59Z, 39 noisy): 12 of 27 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | dot product of 1,000 floats | `math.sumprod(xs, ys)` | 2.94× faster | 3.29× faster |
| default | 1,000 prices (float) × quantities (int) | `math.sumprod(xs, ys)` | 2.93× faster | 3.44× faster |
| default | square with a modulus | `pow(a, 2, m)` | 1.18× slower | 1.55× slower |
| default | power with a modulus, exponent 50 | `pow(a, b, m)` | 1.25× faster | 1.41× faster |
| default | distance in 3D, points are objects | `math.dist((a.x, a.y, a.z), ...)` | 1.08× slower | 1.04× faster |
| default + JIT | dot product of 1,000 floats | `sum(map(operator.mul, xs, ys))` | 1.17× faster | 1.41× faster |
| default + JIT | 1,000 prices (float) × quantities (int) | `math.sumprod(xs, ys)` | 2.03× faster | 2.59× faster |
| default + JIT | count set bits | `x.bit_count()` | 5.30× faster | 6.43× faster |
| default + JIT | square with a modulus | `pow(a, 2, m)` | 1.49× slower | 1.33× slower |
| default + JIT | power with a modulus, exponent 50 | `pow(a, b, m)` | 1.27× faster | 1.09× faster |
| default + JIT | power with a modulus, exponent 6,789 | `pow(a, b, m)` | 358.53× faster | 529.87× faster |
| free-threaded | dot product of 1,000 floats | `math.sumprod(xs, ys)` | 3.88× faster | 3.45× faster |
| free-threaded | 1,000 prices (float) × quantities (int) | `math.sumprod(xs, ys)` | 3.08× faster | 3.61× faster |
| free-threaded | power with a modulus, exponent 50 | `pow(a, b, m)` | 1.26× faster | 1.08× faster |
| free-threaded | distance in 3D, points are tuples | `math.dist(a, b)` | 1.58× faster | 1.32× faster |

## numbers/numpy

In the note: the run of 2027-01-01T05:34Z, 9 of 48 timings noisy.

Other run (2027-01-01T05:56Z, 9 noisy): 29 of 30 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 1,000 numbers | `a * 2.0 + 1.0` | 17.07× faster | 15.39× faster |

## numbers/statistics

In the note: the run of 2027-01-01T04:00Z, 2 of 42 timings noisy.

Other run (2027-01-01T03:00Z, 14 noisy): 26 of 27 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| free-threaded | mean of 10 | `sum(xs) / len(xs)` | 36.55× faster | 31.93× faster |

## objects/attribute-access

In the note: the run of 2027-01-01T04:06Z, 2 of 27 timings noisy.

Other run (2027-01-01T02:55Z, 6 noisy): all 21 ratios are within 10%.

## objects/construction

In the note: the run of 2027-01-01T04:11Z, 3 of 42 timings noisy.

Other run (2027-01-01T03:05Z, 32 noisy): 15 of 33 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | 1,000 records, two fields | `@dataclass` | 1.12× faster | 1.01× faster |
| default | 1,000 records, two fields | `@dataclass(slots=True)` | 1.23× faster | 1.07× faster |
| default | 1,000 records, two fields | `msgspec.Struct, frozen=True` | 1.62× faster | 1.43× faster |
| default | 1,000 records, two fields | `tuple` | 4.53× faster | 3.22× faster |
| default | 1,000 records, ten fields | `@dataclass(slots=True)` | 1.08× faster | 1.29× faster |
| default | 300,000 records, two fields | `@dataclass(slots=True)` | 1.19× faster | 1.07× faster |
| default | 300,000 records, two fields | `msgspec.Struct, frozen=True` | 3.02× faster | 2.69× faster |
| default + JIT | 1,000 records, two fields | `@dataclass` | 1.02× slower | 1.18× faster |
| default + JIT | 1,000 records, two fields | `@dataclass(slots=True)` | 1.12× faster | 1.32× faster |
| default + JIT | 1,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 2.27× slower | 1.86× slower |
| default + JIT | 1,000 records, two fields | `msgspec.Struct, frozen=True` | 1.46× faster | 1.72× faster |
| default + JIT | 1,000 records, two fields | `NamedTuple` | 1.89× slower | 1.41× slower |
| default + JIT | 1,000 records, two fields | `dict` | 1.27× faster | 1.81× faster |
| default + JIT | 1,000 records, two fields | `tuple` | 4.21× faster | 5.93× faster |
| default + JIT | 1,000 records, ten fields | `@dataclass(slots=True)` | 1.16× faster | 1.05× faster |
| default + JIT | 300,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 1.31× slower | 1.49× slower |
| free-threaded | 1,000 records, two fields | `msgspec.Struct, frozen=True` | 1.91× faster | 1.68× faster |
| free-threaded | 300,000 records, two fields | `@dataclass(slots=True, frozen=True)` | 1.28× slower | 1.06× slower |

## objects/copying

In the note: the run of 2027-01-01T04:16Z, 2 of 48 timings noisy.

Other run (2027-01-01T05:04Z, 5 noisy): all 36 ratios are within 10%.

## objects/enums

In the note: the run of 2027-01-01T04:11Z, 22 of 48 timings noisy.

Other run (2027-01-01T03:02Z, 33 noisy): 14 of 30 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | text to member | `BY_VALUE[text], a dict` | 6.22× faster | 5.23× faster |
| default | combine two flags and test one | `Flag` | 30.85× slower | 25.59× slower |
| default + JIT | is this order paid? | `text == StatusText.PAID, a StrEnum` | 1.62× slower | 2.06× slower |
| default + JIT | is this order paid? | `status is Status.PAID` | 1.29× faster | 1.08× faster |
| default + JIT | text to member | `BY_VALUE[text], a dict` | 7.33× faster | 6.44× faster |
| default + JIT | split a line, text to member | `BY_VALUE[text], a dict` | 3.29× faster | 3.82× faster |
| default + JIT | test a flag | `READ_WRITE & Access.WRITE` | 31.03× slower | 37.43× slower |
| default + JIT | test a flag | `Access.WRITE in READ_WRITE` | 5.28× slower | 6.72× slower |
| default + JIT | combine two flags and test one | `Flag` | 46.25× slower | 39.34× slower |
| default + JIT | combine two flags and test one | `IntFlag` | 54.36× slower | 43.67× slower |
| free-threaded | is this order paid? | `status.value == 'paid'` | 4.05× slower | 5.20× slower |
| free-threaded | text to member | `BY_VALUE[text], a dict` | 5.00× faster | 4.52× faster |
| free-threaded | split a line, text to member | `BY_VALUE[text], a dict` | 2.75× faster | 3.20× faster |
| free-threaded | test a flag | `READ_WRITE & Access.WRITE` | 18.98× slower | 24.05× slower |
| free-threaded | test a flag | `Access.WRITE in READ_WRITE` | 3.97× slower | 4.90× slower |
| free-threaded | combine two flags and test one | `Flag` | 28.35× slower | 31.30× slower |

## old-advice/append-loops

In the note: the run of 2027-01-01T04:19Z, 4 of 30 timings noisy.

Other run (2027-01-01T03:03Z, 14 noisy): 16 of 18 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| free-threaded | a list of `x * 2` | `map(lambda)` | 1.02× slower | 1.12× slower |
| free-threaded | a list of `str(x)` | `comprehension` | 1.23× faster | 1.08× faster |

## old-advice/hoisted-methods

In the note: the run of 2027-01-01T02:57Z, 1 of 24 timings noisy.

Other run (2027-01-01T05:01Z, 3 noisy): 11 of 12 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | set.add | `add = seen.add` | 1.15× faster | 1.03× faster |

## old-advice/local-copies

In the note: the run of 2027-01-01T02:57Z, 3 of 21 timings noisy.

Other run (2027-01-01T05:04Z, 4 noisy): all 12 ratios are within 10%.

## old-advice/small-idioms

In the note: the run of 2027-01-01T04:03Z, 0 of 36 timings noisy.

Other run (2027-01-01T03:11Z, 25 noisy): 14 of 18 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | square of an integer | `x * x` | 1.40× faster | 1.58× faster |
| default + JIT | square of a float | `x * x` | 2.54× faster | 3.05× faster |
| free-threaded | square of an integer | `x * x` | 1.41× faster | 1.28× faster |
| free-threaded | compare with None | `x is None` | 1.42× faster | 1.29× faster |

## profiling/sampling-profiler

In the note: the run of 2027-01-01T04:11Z, 7 of 24 timings noisy.

Other run (2027-01-01T03:06Z, 8 noisy): 13 of 18 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default + JIT | a CPU for the profiler | `profiling.sampling, 10 kHz` | 1.02× slower | 1.23× slower |
| default + JIT | one CPU for both | `profiling.sampling, 1 kHz` | 1.08× slower | 1.22× slower |
| default + JIT | one CPU for both | `profiling.sampling, 10 kHz` | 2.14× slower | 1.87× slower |
| default + JIT | one CPU for both | `profiling.tracing` | 2.86× slower | 2.39× slower |
| free-threaded | a CPU for the profiler | `profiling.sampling, 10 kHz` | 1.10× slower | 1.31× slower |

## profiling/tracemalloc

In the note: the run of 2027-01-01T04:14Z, 1 of 12 timings noisy.

Other run (2027-01-01T03:09Z, 3 noisy): 7 of 9 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| free-threaded |  | `tracemalloc.start(25)` | 19.69× slower | 24.22× slower |
| free-threaded |  | `tracemalloc.start(25), 30 calls deep` | 47.47× slower | 55.13× slower |

## startup/interpreter-options

In the note: the run of 2027-01-01T03:01Z, 3 of 24 timings noisy.

Other run (2027-01-01T05:08Z, 0 noisy): all 18 ratios are within 10%.

## startup/lazy-imports

In the note: the run of 2027-01-01T03:06Z, 0 of 12 timings noisy.

Other run (2027-01-01T05:05Z, 0 noisy): all 9 ratios are within 10%.

## strings/build

In the note: the run of 2027-01-01T05:36Z, 4 of 48 timings noisy.

Other run (2027-01-01T05:57Z, 20 noisy): 31 of 39 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | make 1,000 pieces | `text += ..., an inner function uses text` | 1.66× slower | 1.85× slower |
| default | make 1,000 pieces | `text = text + f"row {i}" + "\n"` | 2.41× slower | 2.75× slower |
| default + JIT | make 1,000 pieces | `"".join([... for i in ...])` | 1.27× faster | 1.02× faster |
| free-threaded | make 1,000 pieces | `parts.append(...), then join` | 1.02× faster | 1.17× faster |
| free-threaded | make 1,000 pieces | `text += ..., an inner function uses text` | 1.49× slower | 1.66× slower |
| free-threaded | make 10,000 pieces | `parts.append(...), then join` | 1.08× faster | 1.15× slower |
| free-threaded | make 10,000 pieces | `text = text + f"row {i}\n"` | 1.03× faster | 1.12× slower |
| free-threaded | 1,000 ready pieces | `"".join(pieces)` | 8.42× faster | 7.08× faster |

## strings/formatting

In the note: the run of 2027-01-01T04:15Z, 13 of 36 timings noisy.

Other run (2027-01-01T03:04Z, 15 noisy): 19 of 24 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | five strings | `"".join((...))` | 1.28× faster | 1.55× faster |
| default + JIT | two strings | `f"{a}{b}"` | 1.10× faster | 1.15× slower |
| default + JIT | three strings | `f"{a}/{b}"` | 1.33× faster | 1.21× faster |
| default + JIT | five strings | `"".join((...))` | 1.26× faster | 1.50× faster |
| free-threaded | five strings | `f"/{a}/{b}.txt"` | 1.91× faster | 1.65× faster |

## strings/methods-before-regex

In the note: the run of 2027-01-01T03:17Z, 4 of 36 timings noisy.

Other run (2027-01-01T05:09Z, 4 noisy): 20 of 21 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | extract a field | `re.search(text, line)` | 1.94× slower | 2.20× slower |

## strings/regex-backtracking

In the note: the run of 2027-01-01T04:18Z, 11 of 38 timings noisy.

Other run (2027-01-01T03:08Z, 14 noisy): 19 of 26 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | fails after 18 characters | `\w[\w\s]*:` | 56620.44× faster | 51230.41× faster |
| default | nothing to find in 10,000 characters | `safe.fullmatch(text)` | 4033.24× faster | 4719.10× faster |
| default + JIT | fails after 18 characters | `\w[\w\s]*:` | 61512.20× faster | 54628.40× faster |
| default + JIT | nothing to find in 1,000 characters | `safe.fullmatch(text)` | 417.56× faster | 311.78× faster |
| default + JIT | nothing to find in 10,000 characters | `re2: slow.search(text)` | 15441.81× faster | 17355.67× faster |
| free-threaded | matches | `(?:\w++\s?)++:` | 1.04× faster | 1.23× faster |
| free-threaded | matches | `\w[\w\s]*:` | 1.53× faster | 1.73× faster |

## strings/replace-characters

In the note: the run of 2027-01-01T05:20Z, 2 of 60 timings noisy.

Other run (2027-01-01T05:40Z, 14 noisy): 35 of 36 ratios are within 10%. The others:

| Build | Case | Variant | In the note | Other run |
|---|---|---|---|---|
| default | escape, many matches | `markupsafe.escape(text)` | 1.30× slower | 1.14× slower |

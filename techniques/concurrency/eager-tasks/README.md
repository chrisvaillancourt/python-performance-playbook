# Don't make asyncio tasks for work that doesn't wait

A task goes through the event loop even if its coroutine returns at once. If you can see that an answer is there already, for example in a cache, take it and make tasks only for the rest. When 5% of 1,000 calls had to wait, that was @@ratio: 5% have to wait, "cache first, tasks for the rest"@@ faster than `gather` over all of them.

```python
found = {key: cache[key] for key in keys if key in cache}
missing = [key for key in keys if key not in found]
found |= zip(missing, await asyncio.gather(*[load(key) for key in missing]))
```

If the check is hidden in a library, start the tasks eagerly. An eager task runs at once until its first real wait. With the eager task factory, `gather` was @@ratio: 5% have to wait, "gather(), eager_task_factory"@@ faster, and @@ratio: none has to wait, "gather(), eager_task_factory"@@ when none had to wait.

```python
loop.set_task_factory(asyncio.eager_task_factory)  # 3.12: for every task
group.create_task(fetch(url), eager_start=True)  # 3.14: for one task, in a TaskGroup
```

If no call waits, a plain `await` in a loop is enough. It was @@ratio: none has to wait, "await in a loop, no tasks"@@ faster than `gather`.

## Use it when

- Most calls are answered from a cache, a buffer or a pool, and only some have to wait.

## Don't use it when

- Code relies on the order. An eager task runs before the next line after `create_task`, not at the next `await`.
- The coroutine does a lot of computing before its first wait. That holds up the caller.
- Every task waits for the network. An eager start then saved @@time per task: all have to wait, ("gather()" − "gather(), eager_task_factory") / 1,000@@.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 3 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| none has to wait | `gather()` | 2.04 ms ±5%, baseline | 1.83 ms ±5%, baseline | 2.06 ms ±2%, baseline |
| none has to wait | `gather(), eager_task_factory` | 1.09 ms ±4%, 1.86× faster | 990 µs ±5%, 1.85× faster | 1.13 ms ±1%, 1.82× faster |
| none has to wait | `TaskGroup` | 2.25 ms ±1%, 1.10× slower | 2.03 ms ±4%, 1.11× slower | 2.27 ms ±24%, within noise |
| none has to wait | `TaskGroup, eager_start=True` | 1.74 ms ±6%, 1.17× faster | 1.53 ms ±3%, 1.20× faster | 1.65 ms ±2%, 1.25× faster |
| none has to wait | `cache first, tasks for the rest` | 93.1 µs ±1%, 21.92× faster | 94.7 µs ±3%, 19.32× faster | 102 µs ±3%, 20.16× faster |
| none has to wait | `await in a loop, no tasks` | 117 µs ±1%, 17.42× faster | 111 µs ±1%, 16.48× faster | 122 µs ±2%, 16.94× faster |
| 5% have to wait | `gather()` | 2.1 ms ±5%, baseline | 1.9 ms ±8%, baseline | 2.15 ms ±2%, baseline |
| 5% have to wait | `gather(), eager_task_factory` | 1.19 ms ±4%, 1.76× faster | 1.07 ms ±5%, 1.77× faster | 1.26 ms ±2%, 1.71× faster |
| 5% have to wait | `TaskGroup` | 2.34 ms ±1%, 1.11× slower | 2.08 ms ±4%, within noise | 2.16 ms ±2%, within noise |
| 5% have to wait | `TaskGroup, eager_start=True` | 1.84 ms ±5%, 1.14× faster | 1.6 ms ±3%, 1.19× faster | 1.71 ms ±2%, 1.26× faster |
| 5% have to wait | `cache first, tasks for the rest` | 219 µs ±2%, 9.58× faster | 216 µs ±8%, 8.80× faster | 248 µs ±2%, 8.69× faster |
| all have to wait | `gather()` | 3.05 ms ±1%, baseline | 2.88 ms ±12%, baseline | 2.93 ms ±1%, baseline |
| all have to wait | `gather(), eager_task_factory` | 2.76 ms ±2%, 1.10× faster | 2.52 ms ±3%, within noise | 2.83 ms ±24%, within noise |
| all have to wait | `TaskGroup` | 3.12 ms ±1%, 1.02× slower | 2.66 ms ±2%, within noise | 2.86 ms ±1%, 1.03× faster |
| all have to wait | `TaskGroup, eager_start=True` | 2.8 ms ±1%, 1.09× faster | 2.44 ms ±4%, within noise | 2.53 ms ±2%, 1.16× faster |
| all have to wait | `cache first, tasks for the rest` | 2.88 ms ±1%, 1.06× faster | 2.48 ms ±3%, within noise | 2.85 ms ±2%, within noise |

Each run includes starting and closing the event loop.

## Sources

- [Eager task factory](https://docs.python.org/3.15/library/asyncio-task.html#eager-task-factory)
- [`asyncio.create_task`](https://docs.python.org/3.15/library/asyncio-task.html#asyncio.create_task)

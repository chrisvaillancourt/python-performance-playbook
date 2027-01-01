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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| finish without waiting | `gather()` | 1.87 ms ±4%, baseline | 1.69 ms ±4%, baseline | 2.01 ms ±0%, baseline |
| finish without waiting | `gather(), eager_task_factory` | 980 µs ±3%, 1.91× faster | 888 µs ±3%, 1.90× faster | 1.1 ms ±1%, 1.83× faster |
| finish without waiting | `TaskGroup` | 2.04 ms ±2%, 1.09× slower | 1.84 ms ±3%, 1.09× slower | 2.02 ms ±0%, within noise |
| finish without waiting | `TaskGroup, eager_start=True` | 1.55 ms ±2%, 1.21× faster | 1.43 ms ±2%, 1.18× faster | 1.58 ms ±1%, 1.27× faster |
| finish without waiting | `await in a loop, no tasks` | 94.1 µs ±1%, 19.90× faster | 89.3 µs ±2%, 18.91× faster | 101 µs ±2%, 19.97× faster |
| wait once | `gather()` | 2.58 ms ±1%, baseline | 2.37 ms ±3%, baseline | 2.72 ms ±1%, baseline |
| wait once | `gather(), eager_task_factory` | 2.37 ms ±1%, 1.09× faster | 2.15 ms ±3%, 1.10× faster | 2.43 ms ±1%, 1.12× faster |
| wait once | `TaskGroup` | 2.77 ms ±2%, 1.07× slower | 2.56 ms ±2%, 1.08× slower | 2.73 ms ±1%, within noise |
| wait once | `TaskGroup, eager_start=True` | 2.44 ms ±2%, 1.06× faster | 2.27 ms ±8%, within noise | 2.35 ms ±1%, 1.16× faster |

Each run includes starting and closing the event loop.

## Sources

- [Eager task factory](https://docs.python.org/3.15/library/asyncio-task.html#eager-task-factory)
- [`asyncio.create_task`](https://docs.python.org/3.15/library/asyncio-task.html#asyncio.create_task)

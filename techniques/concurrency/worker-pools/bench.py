"""Run CPU-bound tasks of different sizes in a loop and in pools of four workers."""

import site
from collections.abc import Callable, Iterable
from concurrent.futures import (
    Executor,
    InterpreterPoolExecutor,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
from functools import cache, partial
from itertools import batched
from pathlib import Path

WORKERS = 4


def work(steps: int) -> int:
    total = 0
    for i in range(steps):
        total += i * i & 7
    return total


# Pools are created on first use and reused, so the timings leave out starting the workers.
@cache
def threads() -> Executor:
    return ThreadPoolExecutor(WORKERS)


@cache
def interpreters() -> Executor:
    # Lets the workers import this file when it isn't the main script, as in the tests.
    folder = str(Path(__file__).parent)
    return InterpreterPoolExecutor(WORKERS, initializer=partial(site.addsitedir, folder))


@cache
def processes() -> Executor:
    return ProcessPoolExecutor(WORKERS)


def work_on_all(tasks: Iterable[int]) -> int:
    return sum([work(task) for task in tasks])


def in_pool(pool: Callable[[], Executor], tasks: list[int], chunksize: int = 1) -> int:
    return sum(pool().map(work, tasks, chunksize=chunksize))


def in_batches(pool: Callable[[], Executor], tasks: list[int], size: int) -> int:
    return sum(pool().map(work_on_all, batched(tasks, size, strict=False)))


def one_by_one(count: int, steps: int) -> dict[str, Callable[[], int]]:
    tasks = [steps] * count
    return {
        "loop, no pool": partial(work_on_all, tasks),
        "ThreadPoolExecutor": partial(in_pool, threads, tasks),
        "InterpreterPoolExecutor": partial(in_pool, interpreters, tasks),
        "ProcessPoolExecutor": partial(in_pool, processes, tasks),
    }


def grouped(count: int, steps: int) -> dict[str, Callable[[], int]]:
    """Hand out 16 groups of tasks, four for each worker."""
    tasks = [steps] * count
    size = count // (WORKERS * 4)
    return {
        "ThreadPoolExecutor, batched": partial(in_batches, threads, tasks, size),
        "InterpreterPoolExecutor, batched": partial(in_batches, interpreters, tasks, size),
        "ProcessPoolExecutor, chunksize=": partial(in_pool, processes, tasks, size),
    }


MEDIUM = one_by_one(160, 10_000) | grouped(160, 10_000)
del MEDIUM["ThreadPoolExecutor, batched"]  # Threads do well without it at this size.
CASES = {
    "1,000 tasks of about 20 µs": one_by_one(1000, 1000) | grouped(1000, 1000),
    "160 tasks of about 0.25 ms": MEDIUM,
    "16 tasks of about 5 ms": one_by_one(16, 150_000),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

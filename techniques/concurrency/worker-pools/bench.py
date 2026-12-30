"""Run CPU-bound tasks of different sizes in a loop and in pools of four workers."""

import site
from collections.abc import Callable
from concurrent.futures import (
    Executor,
    InterpreterPoolExecutor,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
from functools import cache, partial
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


def in_loop(tasks: list[int]) -> int:
    return sum([work(task) for task in tasks])


def in_pool(pool: Callable[[], Executor], tasks: list[int], chunksize: int = 1) -> int:
    return sum(pool().map(work, tasks, chunksize=chunksize))


def make_variants(count: int, steps: int) -> dict[str, Callable[[], int]]:
    tasks = [steps] * count
    chunk = max(1, count // (WORKERS * 4))
    return {
        "loop, no pool": partial(in_loop, tasks),
        "ThreadPoolExecutor": partial(in_pool, threads, tasks),
        "InterpreterPoolExecutor": partial(in_pool, interpreters, tasks),
        "ProcessPoolExecutor": partial(in_pool, processes, tasks),
        "ProcessPoolExecutor, chunksize=": partial(in_pool, processes, tasks, chunk),
    }


CASES = {
    "1,000 tasks of about 20 µs": make_variants(1000, 1000),
    "160 tasks of about 0.25 ms": make_variants(160, 10_000),
    "16 tasks of about 4 ms": make_variants(16, 150_000),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

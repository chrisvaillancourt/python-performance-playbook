"""Split two CPU-bound jobs over 1, 2 or 4 threads. Each thread uses only its own data."""

import gc
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

STEPS = 400_000
RECORDS = 40_000
type Job = Callable[[range], int]


def calculate(steps: range) -> int:
    total = 0
    for i in steps:
        x = i & 1023  # Large integers cost more, so keep them small in every thread.
        total += x * x & 7
    return total


def build_records(numbers: range) -> int:
    return len([{"id": i, "tags": [i]} for i in numbers])


def split(job: Job, size: int, threads: int) -> int:
    part = size // threads
    with ThreadPoolExecutor(threads) as pool:
        return sum(pool.map(job, [range(i * part, (i + 1) * part) for i in range(threads)]))


def without_gc(job: Job, size: int, threads: int) -> int:
    gc.disable()
    try:
        return split(job, size, threads)
    finally:
        gc.enable()


CASES = {
    "calculate with small integers": {
        "1 thread": partial(split, calculate, STEPS, 1),
        "2 threads": partial(split, calculate, STEPS, 2),
        "4 threads": partial(split, calculate, STEPS, 4),
    },
    "build 40,000 dicts and lists": {
        "1 thread": partial(split, build_records, RECORDS, 1),
        "2 threads": partial(split, build_records, RECORDS, 2),
        "4 threads": partial(split, build_records, RECORDS, 4),
        "1 thread, gc.disable()": partial(without_gc, build_records, RECORDS, 1),
        "4 threads, gc.disable()": partial(without_gc, build_records, RECORDS, 4),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

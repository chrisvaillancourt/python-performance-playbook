"""Split three CPU-bound jobs over 1, 2 or 4 threads. Each thread uses only its own data."""

import gc
import random
import zlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

STEPS = 400_000
RECORDS = 40_000
random_source = random.Random(1)
WORDS = [random_source.randbytes(4).hex() for _ in range(2000)]
# Text that compresses to about a third, different in each block.
BLOCKS = [" ".join(random_source.choices(WORDS, k=30_000)).encode() for _ in range(4)]
type Job = Callable[[range], int]


def calculate(steps: range) -> int:
    total = 0
    for i in steps:
        x = i & 1023  # Large integers cost more, so keep them small in every thread.
        total += x * x & 7
    return total


def build_records(numbers: range) -> int:
    return len([{"id": i, "tags": [i]} for i in numbers])


def compress(numbers: range) -> int:
    """zlib releases the GIL while it works."""
    return sum([len(zlib.compress(BLOCKS[i])) for i in numbers])


def split(job: Job, size: int, threads: int, parts: int = 0) -> int:
    """Cut the job into as many parts as there are threads, or into `parts`."""
    parts = parts or threads
    part = size // parts
    with ThreadPoolExecutor(threads) as pool:
        return sum(pool.map(job, [range(i * part, (i + 1) * part) for i in range(parts)]))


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
        # Four short lists leave the collector less to look through than a long one.
        "1 thread, the same four parts": partial(split, build_records, RECORDS, 1, parts=4),
        "2 threads": partial(split, build_records, RECORDS, 2),
        "4 threads": partial(split, build_records, RECORDS, 4),
        "1 thread, gc.disable()": partial(without_gc, build_records, RECORDS, 1),
        "4 threads, gc.disable()": partial(without_gc, build_records, RECORDS, 4),
    },
    "compress four blocks with zlib": {
        "1 thread": partial(split, compress, len(BLOCKS), 1),
        "4 threads": partial(split, compress, len(BLOCKS), 4),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

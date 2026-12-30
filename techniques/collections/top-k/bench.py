"""Take the largest few of 10,000 numbers, and drain a heap largest first."""

import heapq
import random
from collections.abc import Callable
from functools import partial

NUMBERS = random.Random(1).choices(range(10**6), k=10_000)


def by_sorting(count: int) -> list[int]:
    return sorted(NUMBERS, reverse=True)[:count]


def by_heap(count: int) -> list[int]:
    return heapq.nlargest(count, NUMBERS)


def negated_heap() -> list[int]:
    heap: list[int] = []
    for number in NUMBERS[:2000]:
        heapq.heappush(heap, -number)
    return [-heapq.heappop(heap) for _ in range(2000)]


def max_heap() -> list[int]:
    heap: list[int] = []
    for number in NUMBERS[:2000]:
        heapq.heappush_max(heap, number)
    return [heapq.heappop_max(heap) for _ in range(2000)]


def make_variants(count: int) -> dict[str, Callable[[], list[int]]]:
    return {
        "sorted(xs, reverse=True)[:k]": partial(by_sorting, count),
        "heapq.nlargest(k, xs)": partial(by_heap, count),
    }


CASES = {
    "largest 10": make_variants(10),
    "largest 1,000": make_variants(1000),
    "largest 5,000": make_variants(5000),
    "push and pop 2,000, largest first": {
        "heappush(heap, -x)": negated_heap,
        "heappush_max(heap, x)": max_heap,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

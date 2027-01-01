"""Take the largest few of some numbers or records, and drain a heap largest first.

Small lists are measured with many different ones in turn. The processor learns the branches of a
small list that is sorted again and again, which made `sorted` look almost three times as fast.
"""

import heapq
import random
from collections.abc import Callable
from functools import partial
from typing import NamedTuple


class Order(NamedTuple):
    id: int
    total: int


NUMBERS = random.Random(1).choices(range(10**6), k=10_000)
ORDERS = [Order(i, number) for i, number in enumerate(NUMBERS)]


def by_sorting(count: int, lists: list[list[int]]) -> list[list[int]]:
    return [sorted(numbers, reverse=True)[:count] for numbers in lists]


def by_heap(count: int, lists: list[list[int]]) -> list[list[int]]:
    return [heapq.nlargest(count, numbers) for numbers in lists]


def orders_by_sorting() -> list[Order]:
    return sorted(ORDERS, key=lambda order: order.total, reverse=True)[:10]


def orders_by_heap() -> list[Order]:
    return heapq.nlargest(10, ORDERS, key=lambda order: order.total)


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


def make_variants(count: int, size: int) -> dict[str, Callable[[], list[list[int]]]]:
    """Cut the 10,000 numbers into lists of this size."""
    lists = [NUMBERS[end - size : end] for end in range(size, len(NUMBERS) + 1, size)]
    return {
        "sorted(xs, reverse=True)[:k]": partial(by_sorting, count, lists),
        "heapq.nlargest(k, xs)": partial(by_heap, count, lists),
    }


CASES = {
    "largest 10 of 100": make_variants(10, 100),
    "largest 10 of 300": make_variants(10, 300),
    "largest 10 of 1,000": make_variants(10, 1000),
    "largest 10 of 10,000": make_variants(10, 10_000),
    "largest 10 of 10,000 orders": {
        "sorted(orders, key=..., reverse=True)[:k]": orders_by_sorting,
        "heapq.nlargest(k, orders, key=...)": orders_by_heap,
    },
    "largest 1,000 of 10,000": make_variants(1000, 10_000),
    "largest 5,000 of 10,000": make_variants(5000, 10_000),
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

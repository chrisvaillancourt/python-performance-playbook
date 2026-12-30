"""Add 1,000 items to one end of a queue and take 1,000 from the other."""

from collections import deque
from collections.abc import Callable
from functools import partial

LISTS = {size: list(range(size)) for size in (10, 1000, 10_000)}
DEQUES = {size: deque(range(size)) for size in LISTS}


def use_list(size: int) -> int:
    queue = LISTS[size]
    for i in range(1000):
        queue.append(i)
        queue.pop(0)
    return len(queue)


def use_deque(size: int) -> int:
    queue = DEQUES[size]
    for i in range(1000):
        queue.append(i)
        queue.popleft()
    return len(queue)


def make_variants(size: int) -> dict[str, Callable[[], int]]:
    return {
        "list, pop(0)": partial(use_list, size),
        "deque, popleft()": partial(use_deque, size),
    }


CASES = {f"{size:,} items waiting": make_variants(size) for size in LISTS}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

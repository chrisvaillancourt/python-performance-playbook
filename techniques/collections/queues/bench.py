"""Add 1,000 items to one end of a queue and take 1,000 from the other, and search a tree."""

from collections import deque
from collections.abc import Callable
from functools import partial

LISTS = {size: list(range(size)) for size in (10, 1000, 10_000)}
DEQUES = {size: deque(range(size)) for size in LISTS}
CHILDREN = [[child for child in (2 * i + 1, 2 * i + 2) if child < 10_000] for i in range(10_000)]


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


def search_with_deque() -> int:
    total = 0
    queue = deque([0])
    while queue:
        node = queue.popleft()
        total += node
        queue.extend(CHILDREN[node])
    return total


def search_with_loop() -> int:
    total = 0
    nodes = [0]
    for node in nodes:  # also reaches the nodes that are added on the way
        total += node
        nodes.extend(CHILDREN[node])
    return total


def make_variants(size: int) -> dict[str, Callable[[], int]]:
    return {
        "list, pop(0)": partial(use_list, size),
        "deque, popleft()": partial(use_deque, size),
    }


CASES = {f"{size:,} items waiting": make_variants(size) for size in LISTS}
CASES["breadth-first search of 10,000 nodes"] = {
    "deque, popleft()": search_with_deque,
    "for node in nodes, which grows": search_with_loop,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

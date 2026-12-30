"""Add up a field of many records: in the order they were made, shuffled, and from one list.

Every variant does the same number of additions per record. Only the memory it touches differs.
"""

import gc
import random
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache


@dataclass(slots=True)
class Request:
    user: int
    path: str
    ms: float


def add_field(requests: list[Request]) -> float:
    total = 0.0
    for request in requests:
        total += request.ms
    return round(total)


def add_numbers(numbers: list[float]) -> float:
    total = 0.0
    for number in numbers:
        total += number
    return round(total)


def make_records(count: int) -> list[tuple[int, str, float]]:
    source = random.Random(1)
    return [
        (source.randrange(max(1, count // 10)), f"/items/{i}", source.random())
        for i in range(count)
    ]


def compare_orders(count: int) -> dict[str, Callable[[], float]]:
    requests = [Request(*record) for record in make_records(count)]
    shuffled = requests.copy()
    random.Random(2).shuffle(shuffled)
    numbers = [request.ms for request in requests]
    return {
        "records in the order they were made": lambda: add_field(requests),
        "the same records, shuffled": lambda: add_field(shuffled),
        "a list with only the numbers": lambda: add_numbers(numbers),
    }


def total_by_user(count: int) -> dict[str, Callable[[], float]]:
    """Read records, add up how long each user waited, and return the longest time."""
    records = make_records(count)

    def group_objects() -> float:
        groups: dict[int, list[Request]] = defaultdict(list)
        for record in records:
            request = Request(*record)
            groups[request.user].append(request)
        totals = {user: sum([item.ms for item in group]) for user, group in groups.items()}
        return round(max(totals.values()), 6)

    def group_without_gc() -> float:
        gc.disable()
        try:
            return group_objects()
        finally:
            gc.enable()

    def add_while_reading() -> float:
        totals: dict[int, float] = defaultdict(float)
        for user, _, ms in records:
            totals[user] += ms
        return round(max(totals.values()), 6)

    return {
        "an object for each, grouped, then added up": group_objects,
        "the same with gc.disable()": group_without_gc,
        "added up while reading": add_while_reading,
    }


SIZES = (1000, 100_000, 1_000_000)
CASES: dict[str, dict[str, Callable[[], float]]]
CASES = {f"{size:,} records": compare_orders(size) for size in SIZES[:2]}
CASES |= {f"total by user, {size:,} records": total_by_user(size) for size in SIZES[:2]}

if __name__ == "__main__":
    import pyperf

    large = cache(compare_orders)  # Too large for the tests, and made only where it is measured.
    CASES[f"{SIZES[2]:,} records"] = {
        name: lambda name=name: large(SIZES[2])[name]() for name in compare_orders(10)
    }
    runner = pyperf.Runner(processes=6)
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

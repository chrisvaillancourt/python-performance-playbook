"""Run the same loop over 6,000 values of one type, or of several in random order.

pyperf runs each variant in its own processes, so the loop specializes for one variant at a time.
"""

import random
from collections import defaultdict
from collections.abc import Callable
from functools import partial
from typing import Any

COUNT = 6000
random_source = random.Random(1)


def make_class() -> type:
    class Record:
        def __init__(self) -> None:
            self.value = 1

    return Record


CLASSES = [make_class() for _ in range(6)]


def make_records(classes: list[type]) -> list[Any]:
    return [kind() for kind in random_source.choices(classes, k=COUNT)]


def read(records: list[Any]) -> int:
    total = 0
    for record in records:
        total += record.value
    return total


def group_and_read(records: list[Any]) -> int:
    groups = defaultdict(list)
    for record in records:
        groups[type(record)].append(record)
    return sum([read(group) for group in groups.values()])


def add_numbers(numbers: list[Any]) -> float:
    total = 0
    for number in numbers:
        total += number * 2
    return total


def add_floats(numbers: list[float]) -> float:
    """The constants are floats too. Otherwise each step would still mix two types."""
    total = 0.0
    for number in numbers:
        total += number * 2.0
    return total


def convert_and_add(numbers: list[Any]) -> float:
    return add_floats(list(map(float, numbers)))


RECORDS = make_records(CLASSES)
MIXED = random_source.choices([1, 1.0], k=COUNT)
CASES: dict[str, dict[str, Callable[[], float]]] = {
    "read an attribute": {
        "one class": partial(read, make_records(CLASSES[:1])),
        "two classes": partial(read, make_records(CLASSES[:2])),
        "six classes": partial(read, RECORDS),
        "six classes, grouped before": partial(read, sorted(RECORDS, key=lambda r: id(type(r)))),
        "six classes, grouped each time": partial(group_and_read, RECORDS),
    },
    "multiply and add": {
        "int and float mixed": partial(add_numbers, MIXED),
        "converted to float before": partial(add_floats, list(map(float, MIXED))),
        "converted to float before, constants int": partial(add_numbers, list(map(float, MIXED))),
        "converted to float each time": partial(convert_and_add, MIXED),
        "all int from the start": partial(add_numbers, [1] * COUNT),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

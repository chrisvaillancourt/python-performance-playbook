"""Run the same loop over 6,000 values of one type, or of several.

pyperf runs each variant in its own processes, so the loop specializes for one variant at a time.
"""

from collections.abc import Callable
from typing import Any

COUNT = 6000


def make_class() -> type:
    class Record:
        def __init__(self) -> None:
            self.value = 1

    return Record


CLASSES = [make_class() for _ in range(6)]


def reader(classes: list[type]) -> Callable[[], int]:
    records: list[Any] = [kind() for kind in classes]

    def read() -> int:
        total = 0
        for record in records:
            total += record.value
        return total

    return read


def adder(numbers: list[float]) -> Callable[[], float]:
    def add() -> float:
        total = 0
        for number in numbers:
            total += number * 2
        return total

    return add


MIXED = [CLASSES[i % 6] for i in range(COUNT)]
CASES = {
    "read an attribute": {
        "one class": reader([CLASSES[0]] * COUNT),
        "two classes": reader([CLASSES[i % 2] for i in range(COUNT)]),
        "six classes": reader(MIXED),
        "six classes, grouped by class": reader(sorted(MIXED, key=id)),
    },
    "multiply and add": {
        "all int": adder([1] * COUNT),
        "all float": adder([1.0] * COUNT),
        "int and float mixed": adder([1.0 if i % 2 else 1 for i in range(COUNT)]),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Hold many numbers as a list of objects or as packed values, and read them again.

The floats of a list that was sorted lie in random order in memory, those of a new list in a row.
"""

import random
from array import array
from collections.abc import Callable, Iterable
from functools import partial

MEASURE_MEMORY = ["build, floats", "build, integers up to 99"]
COUNT = 100_000
AS_LIST = [i * 0.5 for i in range(COUNT)]
random_source = random.Random(1)
MILLION = [random_source.random() for _ in range(1_000_000)]
SORTED_MILLION = sorted(MILLION)


def build_list() -> int:
    return len([i * 0.5 for i in range(COUNT)])


def build_array() -> int:
    return len(array("d", (i * 0.5 for i in range(COUNT))))


def build_small_list() -> int:
    return len([i % 100 for i in range(COUNT)])


def build_small_array(code: str) -> int:
    return len(array(code, (i % 100 for i in range(COUNT))))


def add_up(numbers: Iterable[float]) -> float:
    return sum(numbers)


def loop(numbers: Iterable[float]) -> float:
    total = 0.0
    for x in numbers:
        total += x * 2
    return total


def read_with(
    func: Callable[[Iterable[float]], float], numbers: list[float]
) -> dict[str, Callable[[], float]]:
    return {"list": partial(func, numbers), 'array("d")': partial(func, array("d", numbers))}


CASES = {
    "build, floats": {"list": build_list, 'array("d")': build_array},
    "build, integers up to 99": {
        "list": build_small_list,
        'array("q")': partial(build_small_array, "q"),
        'array("h")': partial(build_small_array, "h"),
    },
    "sum() of 100,000": read_with(add_up, AS_LIST),
    "loop over 100,000": read_with(loop, AS_LIST),
    "sum() of 1,000,000": read_with(add_up, MILLION),
    "sum() of 1,000,000, sorted before": read_with(add_up, SORTED_MILLION),
    "loop over 1,000,000, sorted before": read_with(loop, SORTED_MILLION),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

# /// script
# dependencies = ["sortedcontainers>=2.4"]
# ///
"""Search a sorted list of 10,000 numbers, and keep lists of two sizes sorted while adding more."""

import random
from bisect import bisect_left, insort
from collections.abc import Callable
from functools import partial

from sortedcontainers import SortedList

random_source = random.Random(1)
NUMBERS = sorted(random_source.sample(range(10**7), 10_000))
WANTED = random_source.choices(NUMBERS, k=10)
NEW = random_source.sample(range(10**7), 100)
SORTED_LIST = SortedList(NUMBERS)


def scan() -> list[int]:
    return [next(i for i, x in enumerate(NUMBERS) if x >= value) for value in WANTED]


def index() -> list[int]:
    return [NUMBERS.index(value) for value in WANTED]


def bisect() -> list[int]:
    return [bisect_left(NUMBERS, value) for value in WANTED]


def bisect_sorted_list() -> list[int]:
    return [SORTED_LIST.bisect_left(value) for value in WANTED]


def sort_each_time() -> list[int]:
    numbers = NUMBERS.copy()
    for number in NEW:
        numbers.append(number)
        numbers.sort()
    return numbers


def insert_in_order() -> list[int]:
    numbers = NUMBERS.copy()
    for number in NEW:
        insort(numbers, number)
    return numbers


def sort_once() -> list[int]:
    numbers = NUMBERS.copy()
    numbers.extend(NEW)
    numbers.sort()
    return numbers


def add_and_remove_in_list(numbers: list[int]) -> int:
    """Leave the list as it was, so that no run has to copy it."""
    for number in NEW:
        insort(numbers, number)
    middle = numbers[len(numbers) // 2]
    for number in NEW:
        del numbers[bisect_left(numbers, number)]
    return middle


def add_and_remove_in_sorted_list(numbers: SortedList) -> int:
    for number in NEW:
        numbers.add(number)
    middle = numbers[len(numbers) // 2]
    for number in NEW:
        numbers.remove(number)
    return middle


def make_variants(numbers: list[int]) -> dict[str, Callable[[], int]]:
    return {
        "insort(), del numbers[i]": partial(add_and_remove_in_list, numbers),
        "SortedList.add(), remove()": partial(add_and_remove_in_sorted_list, SortedList(numbers)),
    }


CASES = {
    "find 10 positions": {
        "loop until x >= value": scan,
        "numbers.index(value)": index,
        "bisect_left(numbers, value)": bisect,
        "SortedList.bisect_left(value)": bisect_sorted_list,
    },
    "add 100 numbers": {
        "append() and sort() each time": sort_each_time,
        "insort()": insert_in_order,
        "extend(), then sort() once": sort_once,
    },
    "add 100, then remove them, 10,000 items": make_variants(NUMBERS.copy()),
    "add 100, then remove them, 1,000,000 items": make_variants(list(range(0, 10**7, 10))),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

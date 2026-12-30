"""Search a sorted list of 10,000 numbers, and keep it sorted while adding 100 more."""

import random
from bisect import bisect_left, insort

random_source = random.Random(1)
NUMBERS = sorted(random_source.sample(range(10**7), 10_000))
WANTED = random_source.choices(NUMBERS, k=10)
NEW = random_source.sample(range(10**7), 100)


def scan() -> list[int]:
    return [next(i for i, x in enumerate(NUMBERS) if x >= value) for value in WANTED]


def index() -> list[int]:
    return [NUMBERS.index(value) for value in WANTED]


def bisect() -> list[int]:
    return [bisect_left(NUMBERS, value) for value in WANTED]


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


CASES = {
    "find 10 positions": {
        "loop until x >= value": scan,
        "numbers.index(value)": index,
        "bisect_left(numbers, value)": bisect,
    },
    "add 100 numbers": {
        "append() and sort() each time": sort_each_time,
        "insort()": insert_in_order,
        "extend(), then sort() once": sort_once,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Test 10,000 values in random order against collections of different sizes.

Half of the values are present. They have to be many and in random order, because the processor
learns a short or regular sequence of hits and misses.
"""

import enum
import random
from collections.abc import Callable, Container, Iterable
from functools import partial


class Status(enum.Enum):
    OPEN = 1
    PAID = 2
    SENT = 3
    LOST = 4


COUNT = 10_000
STATUSES = random.Random(1).choices(list(Status), k=COUNT)


def count(known: Container[object], values: Iterable[object]) -> int:
    found = 0
    for value in values:
        if value in known:
            found += 1
    return found


def split_and_count(known: Container[object], text: str) -> int:
    """The strings are new, so they have no hash yet and aren't the same objects as the items."""
    return count(known, text.split(","))


def make_data(size: int) -> tuple[list[str], list[str]]:
    items = [f"item{i}" for i in range(size)]
    others = [f"other{i}" for i in range(500)]
    source = random.Random(1)
    return items, [source.choice(source.choice([items, others])) for _ in range(COUNT)]


def seen_before(size: int) -> dict[str, Callable[[], int]]:
    items, values = make_data(size)
    return {"list": partial(count, items, values), "set": partial(count, set(items), values)}


def just_read(size: int) -> dict[str, Callable[[], int]]:
    items, values = make_data(size)
    text = ",".join(values)
    return {
        "list": partial(split_and_count, items, text),
        "set": partial(split_and_count, set(items), text),
    }


def in_parentheses() -> int:
    found = 0
    for status in STATUSES:
        if status in (Status.OPEN, Status.PAID):
            found += 1
    return found


def in_braces() -> int:
    found = 0
    for status in STATUSES:
        if status in {Status.OPEN, Status.PAID}:
            found += 1
    return found


CASES = {
    "2 strings": seen_before(2),
    "10 strings": seen_before(10),
    "100 strings": seen_before(100),
    "2 strings, values split from a text": just_read(2),
    "10 strings, values split from a text": just_read(10),
    "2 enum members": {
        "list": partial(count, [Status.OPEN, Status.PAID], STATUSES),
        "set": partial(count, {Status.OPEN, Status.PAID}, STATUSES),
    },
    "2 enum members, written in place": {
        "x in (Status.OPEN, Status.PAID)": in_parentheses,
        "x in {Status.OPEN, Status.PAID}": in_braces,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

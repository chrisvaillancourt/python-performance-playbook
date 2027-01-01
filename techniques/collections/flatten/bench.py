"""Join a list of lists into one list, for three lengths of sublists, and loop over the items."""

from collections.abc import Callable
from functools import partial
from itertools import chain


def nested(lists: list[list[int]]) -> list[int]:
    return [x for xs in lists for x in xs]


def from_iterable(lists: list[list[int]]) -> list[int]:
    return list(chain.from_iterable(lists))


def extend(lists: list[list[int]]) -> list[int]:
    out: list[int] = []
    for xs in lists:
        out.extend(xs)
    return out


def unpack(lists: list[list[int]]) -> list[int]:
    return [*xs for xs in lists]


def add_up_nested(lists: list[list[int]]) -> int:
    total = 0
    for xs in lists:
        for x in xs:
            total += x
    return total


def add_up_chain(lists: list[list[int]]) -> int:
    total = 0
    for x in chain.from_iterable(lists):
        total += x
    return total


def add_up_unpacked(lists: list[list[int]]) -> int:
    total = 0
    for x in [*xs for xs in lists]:
        total += x
    return total


def make_lists(count: int, length: int) -> list[list[int]]:
    return [list(range(length)) for _ in range(count)]


def make_variants(count: int, length: int) -> dict[str, Callable[[], list[int]]]:
    lists = make_lists(count, length)
    return {
        "[x for xs in lists for x in xs]": partial(nested, lists),
        "list(chain.from_iterable(lists))": partial(from_iterable, lists),
        "out.extend(xs) in a loop": partial(extend, lists),
        "[*xs for xs in lists]": partial(unpack, lists),
    }


SHORT = make_lists(1000, 3)
CASES = {
    "10,000 lists of 1": make_variants(10_000, 1),
    "1,000 lists of 3": make_variants(1000, 3),
    "100 lists of 100": make_variants(100, 100),
    "only add up 1,000 lists of 3": {
        "for xs in lists: for x in xs": partial(add_up_nested, SHORT),
        "for x in chain.from_iterable(lists)": partial(add_up_chain, SHORT),
        "for x in [*xs for xs in lists]": partial(add_up_unpacked, SHORT),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

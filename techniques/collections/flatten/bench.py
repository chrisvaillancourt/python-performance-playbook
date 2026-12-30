"""Join a list of lists into one list, for many short sublists and for a few long ones."""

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


def make_variants(count: int, length: int) -> dict[str, Callable[[], list[int]]]:
    lists = [list(range(length)) for _ in range(count)]
    return {
        "[x for xs in lists for x in xs]": partial(nested, lists),
        "list(chain.from_iterable(lists))": partial(from_iterable, lists),
        "out.extend(xs) in a loop": partial(extend, lists),
        "[*xs for xs in lists]": partial(unpack, lists),
    }


CASES = {
    "1,000 lists of 3": make_variants(1000, 3),
    "100 lists of 100": make_variants(100, 100),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

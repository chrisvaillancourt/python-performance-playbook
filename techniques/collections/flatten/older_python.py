"""Flatten lists without the syntax of 3.15, to see what is best on an older version of Python.

Prints how much faster each way is than the nested comprehension. bench.py can't run there, because
`[*xs for xs in lists]` is a syntax error.

uv run --no-project -p 3.14 older_python.py
"""

import platform
import timeit
from collections.abc import Callable
from functools import partial
from itertools import chain

Lists = list[list[int]]


def nested(lists: Lists) -> list[int]:
    return [x for xs in lists for x in xs]


def from_iterable(lists: Lists) -> list[int]:
    return list(chain.from_iterable(lists))


def extend(lists: Lists) -> list[int]:
    out: list[int] = []
    for xs in lists:
        out.extend(xs)
    return out


def seconds(func: Callable[[Lists], list[int]], lists: Lists) -> float:
    return min(timeit.repeat(partial(func, lists), number=200, repeat=20))


if __name__ == "__main__":
    print(f"CPython {platform.python_version()}")
    for count, length in ((10_000, 1), (1000, 3), (100, 100)):
        lists = [list(range(length)) for _ in range(count)]
        baseline = seconds(nested, lists)
        for func in (extend, from_iterable):
            ratio = baseline / seconds(func, lists)
            print(f"{count:6,} lists of {length:3}: {func.__name__} {ratio:.2f}x as fast")

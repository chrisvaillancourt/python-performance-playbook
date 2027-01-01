"""Walk 10,000 numbers in batches of two sizes, and in overlapping pairs."""

from collections.abc import Callable, Iterator
from functools import partial
from itertools import batched, pairwise
from operator import sub

NUMBERS = [i * 7919 % 10_007 for i in range(10_000)]


def read() -> Iterator[int]:
    """Stand in for a file or a query that gives one row at a time."""
    yield from NUMBERS


def slices(numbers: list[int], size: int) -> int:
    total = 0
    for start in range(0, len(numbers), size):
        total += len(numbers[start : start + size])
    return total


def with_batched(size: int) -> int:
    total = 0
    for batch in batched(NUMBERS, size, strict=False):
        total += len(batch)
    return total


def list_then_slices() -> int:
    return slices(list(read()), 1000)


def batched_rows() -> int:
    total = 0
    for batch in batched(read(), 1000, strict=False):
        total += len(batch)
    return total


def by_index() -> list[int]:
    return [NUMBERS[i + 1] - NUMBERS[i] for i in range(len(NUMBERS) - 1)]


def with_zip() -> list[int]:
    return [after - before for before, after in zip(NUMBERS, NUMBERS[1:], strict=False)]


def with_pairwise() -> list[int]:
    return [after - before for before, after in pairwise(NUMBERS)]


def with_map() -> list[int]:
    return list(map(sub, NUMBERS[1:], NUMBERS, strict=False))


def make_variants(size: int) -> dict[str, Callable[[], int]]:
    return {
        "xs[i : i + n]": partial(slices, NUMBERS, size),
        "batched(xs, n)": partial(with_batched, size),
    }


CASES = {
    "batches of 10 from a list": make_variants(10),
    "batches of 1,000 from a list": make_variants(1000),
    "batches of 1,000 from a generator": {
        "xs = list(rows), then xs[i : i + n]": list_then_slices,
        "batched(rows, n)": batched_rows,
    },
    "neighboring pairs": {
        "xs[i + 1] - xs[i]": by_index,
        "zip(xs, xs[1:])": with_zip,
        "pairwise(xs)": with_pairwise,
        "map(operator.sub, xs[1:], xs)": with_map,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

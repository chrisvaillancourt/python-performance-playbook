"""Look up 1,000 keys in a dict when a known share of them is missing."""

from collections.abc import Callable
from functools import partial

DATA = {i: i for i in range(1000)}


def with_try(keys: list[int]) -> int:
    total = 0
    for key in keys:
        try:
            total += DATA[key]
        except KeyError:
            pass
    return total


def with_get(keys: list[int]) -> int:
    total = 0
    for key in keys:
        total += DATA.get(key, 0)
    return total


def with_in(keys: list[int]) -> int:
    total = 0
    for key in keys:
        if key in DATA:
            total += DATA[key]
    return total


def make_variants(missing_percent: int) -> dict[str, Callable[[], int]]:
    keys = [-1 if i * 37 % 100 < missing_percent else i for i in range(1000)]
    return {
        "try / except KeyError": partial(with_try, keys),
        "data.get(key, 0)": partial(with_get, keys),
        "if key in data": partial(with_in, keys),
    }


CASES = {f"{percent}% missing": make_variants(percent) for percent in (0, 10, 50)}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

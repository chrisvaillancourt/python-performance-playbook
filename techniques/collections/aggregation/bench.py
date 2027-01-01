"""Reduce 10,000 numbers to one value with a loop, a generator expression and a built-in."""

import math
from collections.abc import Callable
from functools import partial

# Multiples of 0.5 add up without rounding, so all variants return the same value.
NUMBERS = [i * 0.5 for i in range(10_000)]
EARLY_MATCH = [*NUMBERS[:1000], -1.0, *NUMBERS[1000:]]


def sum_loop() -> float:
    total = 0.0
    for x in NUMBERS:
        total += x
    return total


def sum_generator() -> float:
    return sum(x for x in NUMBERS)


def sum_builtin() -> float:
    return sum(NUMBERS)


def any_loop(numbers: list[float]) -> bool:
    for x in numbers:
        if x < 0:
            return True
    return False


def any_generator(numbers: list[float]) -> bool:
    return any(x < 0 for x in numbers)


def min_builtin(numbers: list[float]) -> bool:
    return min(numbers, default=0) < 0


def any_variants(numbers: list[float]) -> dict[str, Callable[[], bool]]:
    return {
        "loop with return": partial(any_loop, numbers),
        "any(x < 0 for x in xs)": partial(any_generator, numbers),
        "min(xs, default=0) < 0": partial(min_builtin, numbers),
    }


def squares_loop() -> float:
    total = 0.0
    for x in NUMBERS:
        total += x * x
    return total


def squares_generator() -> float:
    return sum(x * x for x in NUMBERS)


def squares_list() -> float:
    return sum([x * x for x in NUMBERS])


def squares_sumprod() -> float:
    return math.sumprod(NUMBERS, NUMBERS)


CASES = {
    "add them up": {
        "loop": sum_loop,
        "sum(x for x in xs)": sum_generator,
        "sum(xs)": sum_builtin,
    },
    "is any negative? (none is)": any_variants(NUMBERS),
    "is any negative? (number 1,001 is)": any_variants(EARLY_MATCH),
    "sum of squares": {
        "loop": squares_loop,
        "sum(x * x for x in xs)": squares_generator,
        "sum([x * x for x in xs])": squares_list,
        "math.sumprod(xs, xs)": squares_sumprod,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

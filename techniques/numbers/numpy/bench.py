# /// script
# dependencies = ["numpy>=2.6"]
# ///
"""Compute x * 2 + 1 for lists and arrays of different sizes, and loop over both."""

from collections.abc import Callable

import numpy as np


def loop(values: list[float] | np.ndarray) -> float:
    total = 0.0
    for value in values:
        total += value
    return float(total)


def make_variants(size: int) -> dict[str, Callable[[], float]]:
    values = [i * 0.5 for i in range(size)]
    array = np.array(values)
    return {
        "[x * 2 + 1 for x in xs]": lambda: [x * 2 + 1 for x in values][-1],
        "a * 2 + 1": lambda: float((array * 2 + 1)[-1]),
        "convert the list, compute, convert back": lambda: (np.array(values) * 2 + 1).tolist()[-1],
    }


VALUES = [i * 0.5 for i in range(1000)]
ARRAY = np.array(VALUES)
CASES = {
    "10 numbers": make_variants(10),
    "100 numbers": make_variants(100),
    "1,000 numbers": make_variants(1000),
    "100,000 numbers": make_variants(100_000),
    "Python loop over 1,000": {
        "for x in xs": lambda: loop(VALUES),
        "for x in a": lambda: loop(ARRAY),
        "for x in a.tolist()": lambda: loop(ARRAY.tolist()),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

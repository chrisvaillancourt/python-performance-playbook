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
    array = np.arange(size) * 0.5
    values = array.tolist()
    return {
        "[x * 2.0 + 1.0 for x in xs]": lambda: [x * 2.0 + 1.0 for x in values][-1],
        "a * 2.0 + 1.0": lambda: float((array * 2.0 + 1.0)[-1]),
    }


def round_trip() -> float:
    return (np.array(VALUES) * 2.0 + 1.0).tolist()[-1]


def compute_into(array: np.ndarray) -> Callable[[], float]:
    """Use one buffer for both steps and for every call."""
    buffer = np.empty_like(array)

    def compute() -> float:
        np.multiply(array, 2.0, out=buffer)
        np.add(buffer, 1.0, out=buffer)
        return float(buffer[-1])

    return compute


ARRAY = np.arange(1000) * 0.5
VALUES = ARRAY.tolist()
CASES = {
    "10 numbers": make_variants(10),
    "100 numbers": make_variants(100),
    "1,000 numbers": {
        **make_variants(1000),
        "convert the list, compute, convert back": round_trip,
    },
    "100,000 numbers": {
        **make_variants(100_000),
        "both steps with out=buffer": compute_into(np.arange(100_000) * 0.5),
    },
    "5,000,000 numbers": {
        **make_variants(5_000_000),
        "both steps with out=buffer": compute_into(np.arange(5_000_000) * 0.5),
    },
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

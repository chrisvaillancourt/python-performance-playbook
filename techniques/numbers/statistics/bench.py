"""Mean, deviation and percentiles of 1,000 response times."""

import math
import random
import statistics
from operator import itemgetter

random_source = random.Random(1)
TIMES = [round(random_source.lognormvariate(3, 0.8), 1) for _ in range(1000)]


def mean_by_hand() -> float:
    return round(math.fsum(TIMES) / len(TIMES), 9)


def deviation_by_hand() -> float:
    mean = math.fsum(TIMES) / len(TIMES)
    squares = [(value - mean) ** 2 for value in TIMES]
    return round(math.sqrt(math.fsum(squares) / (len(TIMES) - 1)), 9)


def percentiles(values: list[float], *wanted: int) -> list[float]:
    """Return what statistics.quantiles(values, n=100) has at these percentages."""
    ordered = sorted(values)
    result = []
    for percent in wanted:
        position, part = divmod(percent * (len(ordered) + 1), 100)
        position = min(max(position, 1), len(ordered) - 1)
        part = percent * (len(ordered) + 1) - position * 100
        low, high = ordered[position - 1], ordered[position]
        result.append((low * (100 - part) + high * part) / 100)
    return result


pick = itemgetter(49, 94, 98)
CASES = {
    "mean": {
        "statistics.mean": lambda: round(statistics.mean(TIMES), 9),
        "statistics.fmean": lambda: round(statistics.fmean(TIMES), 9),
        "math.fsum(xs) / len(xs)": mean_by_hand,
    },
    "standard deviation": {
        "statistics.stdev": lambda: round(statistics.stdev(TIMES), 9),
        "a comprehension and math.fsum": deviation_by_hand,
    },
    "p50, p95 and p99": {
        "statistics.quantiles(xs, n=100)": lambda: list(pick(statistics.quantiles(TIMES, n=100))),
        "sort once, compute three": lambda: percentiles(TIMES, 50, 95, 99),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Mean, deviation and percentiles of 1,000 response times, and of ten."""

import math
import random
import statistics
from collections.abc import Callable
from operator import itemgetter

random_source = random.Random(1)
TIMES = [round(random_source.lognormvariate(3, 0.8), 1) for _ in range(1000)]


def deviation_with_fsum(values: list[float]) -> float:
    mean = math.fsum(values) / len(values)
    squares = [(value - mean) ** 2 for value in values]
    return math.sqrt(math.fsum(squares) / (len(values) - 1))


def deviation_with_dist(values: list[float]) -> float:
    """The distance from a point whose coordinates are all the mean, with the loop in C."""
    count = len(values)
    return math.dist(values, [sum(values) / count] * count) / math.sqrt(count - 1)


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


def means(values: list[float]) -> dict[str, Callable[[], object]]:
    return {
        "statistics.mean": lambda: round(statistics.mean(values), 9),
        "statistics.fmean": lambda: round(statistics.fmean(values), 9),
        "sum(xs) / len(xs)": lambda: round(sum(values) / len(values), 9),
    }


def deviations(values: list[float]) -> dict[str, Callable[[], object]]:
    return {
        "statistics.stdev": lambda: round(statistics.stdev(values), 9),
        "a comprehension and math.fsum": lambda: round(deviation_with_fsum(values), 9),
        "math.dist(xs, [mean] * n) / sqrt(n - 1)": lambda: round(deviation_with_dist(values), 9),
    }


pick = itemgetter(49, 94, 98)
CASES: dict[str, dict[str, Callable[[], object]]] = {
    "mean of 1,000": means(TIMES),
    "mean of 10": means(TIMES[:10]),
    "standard deviation of 1,000": deviations(TIMES),
    "standard deviation of 10": deviations(TIMES[:10]),
    "p50, p95 and p99 of 1,000": {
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

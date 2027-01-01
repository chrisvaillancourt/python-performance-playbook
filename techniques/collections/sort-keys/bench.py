"""Sort 10,000 records by one field, and sort numbers that are random, ordered or mixed."""

import random
from functools import cmp_to_key
from operator import itemgetter

NUMBERS = random.Random(1).choices(range(10**6), k=10_000)
RECORDS = [{"score": number, "name": f"user{i}"} for i, number in enumerate(NUMBERS)]
MIXED = [float(number) if i % 2 else number for i, number in enumerate(NUMBERS)]
ORDERED = sorted(NUMBERS)


def with_comparison() -> list[dict]:
    return sorted(RECORDS, key=cmp_to_key(lambda a, b: a["score"] - b["score"]))


def with_lambda() -> list[dict]:
    return sorted(RECORDS, key=lambda record: record["score"])


def with_itemgetter() -> list[dict]:
    return sorted(RECORDS, key=itemgetter("score"))


def sort_integers() -> list[float]:
    return sorted(NUMBERS)


def sort_ordered() -> list[float]:
    return sorted(ORDERED)


def sort_mixed() -> list[float]:
    return sorted(MIXED)


def sort_mixed_by_float() -> list[float]:
    return sorted(MIXED, key=float)


def sort_converted() -> list[float]:
    return sorted(map(float, MIXED))


CASES = {
    "10,000 records": {
        "key=lambda": with_lambda,
        "key=itemgetter": with_itemgetter,
        "key=cmp_to_key": with_comparison,
    },
    "10,000 integers": {
        "random order": sort_integers,
        "already in order": sort_ordered,
    },
    "10,000 integers and floats": {
        "sorted(xs)": sort_mixed,
        "sorted(xs, key=float)": sort_mixed_by_float,
        "sorted(map(float, xs))": sort_converted,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Group and count 10,000 records by a key with 250 different values."""

from collections import Counter, defaultdict
from itertools import groupby
from operator import itemgetter

PAIRS = [(f"customer{i * 7919 % 250}", i) for i in range(10_000)]
NAMES = [name for name, _ in PAIRS]


def with_setdefault() -> dict[str, list[int]]:
    groups: dict[str, list[int]] = {}
    for name, value in PAIRS:
        groups.setdefault(name, []).append(value)
    return groups


def with_defaultdict() -> dict[str, list[int]]:
    groups = defaultdict(list)
    for name, value in PAIRS:
        groups[name].append(value)
    return groups


def with_groupby() -> dict[str, list[int]]:
    ordered = sorted(PAIRS, key=itemgetter(0))
    return {name: [value for _, value in group] for name, group in groupby(ordered, itemgetter(0))}


def count_with_get() -> dict[str, int]:
    counts: dict[str, int] = {}
    for name in NAMES:
        counts[name] = counts.get(name, 0) + 1
    return counts


def count_with_defaultdict() -> dict[str, int]:
    counts: defaultdict[str, int] = defaultdict(int)
    for name in NAMES:
        counts[name] += 1
    return counts


def count_with_counter() -> dict[str, int]:
    return Counter(NAMES)


CASES = {
    "group": {
        "setdefault(key, []).append()": with_setdefault,
        "defaultdict(list)": with_defaultdict,
        "sorted() and itertools.groupby": with_groupby,
    },
    "count": {
        "counts.get(key, 0) + 1": count_with_get,
        "defaultdict(int)": count_with_defaultdict,
        "Counter(names)": count_with_counter,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Group and count 10,000 records by a key with 250 or with 5,000 different values."""

from collections import Counter, defaultdict
from collections.abc import Callable
from functools import partial
from itertools import groupby
from operator import itemgetter

Pairs = list[tuple[str, int]]


def make_pairs(customers: int) -> Pairs:
    return [(f"customer{i * 7919 % customers}", i) for i in range(10_000)]


PAIRS = make_pairs(250)
NAMES = [name for name, _ in PAIRS]


def with_setdefault(pairs: Pairs) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = {}
    for name, value in pairs:
        groups.setdefault(name, []).append(value)
    return groups


def with_defaultdict(pairs: Pairs) -> dict[str, list[int]]:
    groups = defaultdict(list)
    for name, value in pairs:
        groups[name].append(value)
    return groups


def with_groupby(pairs: Pairs) -> dict[str, list[int]]:
    ordered = sorted(pairs, key=itemgetter(0))
    return {name: [value for _, value in group] for name, group in groupby(ordered, itemgetter(0))}


def count_with_get(names: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    return counts


def count_with_defaultdict() -> dict[str, int]:
    counts: defaultdict[str, int] = defaultdict(int)
    for name in NAMES:
        counts[name] += 1
    return counts


def count_field_with_get() -> dict[str, int]:
    counts: dict[str, int] = {}
    for name, _ in PAIRS:
        counts[name] = counts.get(name, 0) + 1
    return counts


def count_field_with_generator() -> dict[str, int]:
    return Counter(row[0] for row in PAIRS)


def count_field_with_map() -> dict[str, int]:
    return Counter(map(itemgetter(0), PAIRS))


def group_variants(pairs: Pairs) -> dict[str, Callable[[], dict[str, list[int]]]]:
    return {
        "setdefault(key, []).append()": partial(with_setdefault, pairs),
        "defaultdict(list)": partial(with_defaultdict, pairs),
        "sorted() and itertools.groupby": partial(with_groupby, pairs),
    }


CASES = {
    "group, 40 records for each key": group_variants(PAIRS),
    "group, 2 records for each key": group_variants(make_pairs(5000)),
    "count 10,000 names": {
        "counts.get(key, 0) + 1": partial(count_with_get, NAMES),
        "defaultdict(int)": count_with_defaultdict,
        "Counter(names)": partial(Counter, NAMES),
    },
    "count 10 names": {
        "counts.get(key, 0) + 1": partial(count_with_get, NAMES[:10]),
        "Counter(names)": partial(Counter, NAMES[:10]),
    },
    "count a field of 10,000 records": {
        "counts.get(key, 0) + 1": count_field_with_get,
        "Counter(row[0] for row in rows)": count_field_with_generator,
        "Counter(map(itemgetter(0), rows))": count_field_with_map,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

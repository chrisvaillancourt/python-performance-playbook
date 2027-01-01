"""Combine two collections of 10,000 strings, and compare dicts of equal and of unequal size."""

from collections.abc import Callable
from functools import partial

KEYS = [f"key{i}" for i in range(100_010)]
LEFT = set(KEYS[:10_000])
RIGHT = set(KEYS[5000:15_000])
OUTSIDE = KEYS[:4000]
OLD = {key: i for i, key in enumerate(KEYS[:10_000])}
CHANGED = {key: -i if i % 100 == 0 else i for key, i in OLD.items()}


def common_by_loop() -> set[str]:
    return {x for x in LEFT if x in RIGHT}


def common_by_operator() -> set[str]:
    return LEFT & RIGHT


def overlap_by_loop() -> bool:
    for x in OUTSIDE:
        if x in RIGHT:
            return True
    return False


def overlap_by_method() -> bool:
    return not RIGHT.isdisjoint(OUTSIDE)


def removed_by_loop(old: dict[str, int], new: dict[str, int]) -> set[str]:
    return {key for key in old if key not in new}


def removed_by_view(old: dict[str, int], new: dict[str, int]) -> set[str]:
    return old.keys() - new.keys()


def changed_by_loop() -> dict[str, int]:
    return {k: v for k, v in CHANGED.items() if k not in OLD or OLD[k] != v}


def changed_by_view() -> dict[str, int]:
    return dict(CHANGED.items() - OLD.items())


def removed_variants(old: list[str], new: list[str]) -> dict[str, Callable[[], set[str]]]:
    dicts = dict.fromkeys(old, 0), dict.fromkeys(new, 0)
    return {
        "{k for k in old if k not in new}": partial(removed_by_loop, *dicts),
        "old.keys() - new.keys()": partial(removed_by_view, *dicts),
    }


CASES = {
    "members in both sets": {
        "{x for x in a if x in b}": common_by_loop,
        "a & b": common_by_operator,
    },
    "any overlap, when there is none": {
        "loop with return": overlap_by_loop,
        "not b.isdisjoint(a)": overlap_by_method,
    },
    "missing keys, half of 10,000": removed_variants(KEYS[:10_000], KEYS[5000:15_000]),
    "missing keys, 1% of 10,000": removed_variants(KEYS[:10_000], KEYS[100:10_100]),
    "missing keys, 5 of 10, new has 100,000": removed_variants(KEYS[:10], KEYS[5:100_005]),
    "changed items, 1% of 10,000": {
        "{k: v for k, v in new.items() if ...}": changed_by_loop,
        "dict(new.items() - old.items())": changed_by_view,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

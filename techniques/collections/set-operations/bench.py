"""Combine two collections of 10,000 with half of their members in common."""

LEFT = set(range(10_000))
RIGHT = set(range(5000, 15_000))
OLD = {i: i for i in range(10_000)}
NEW = {i: i for i in range(5000, 15_000)}


def common_by_loop() -> set[int]:
    return {x for x in LEFT if x in RIGHT}


def common_by_operator() -> set[int]:
    return LEFT & RIGHT


def disjoint_by_loop() -> bool:
    return any(x in RIGHT for x in range(4000))


def disjoint_by_method() -> bool:
    return not RIGHT.isdisjoint(range(4000))


def removed_by_loop() -> set[int]:
    return {key for key in OLD if key not in NEW}


def removed_by_view() -> set[int]:
    return OLD.keys() - NEW.keys()


CASES = {
    "members in both sets": {
        "{x for x in a if x in b}": common_by_loop,
        "a & b": common_by_operator,
    },
    "any overlap, when there is none": {
        "any(x in b for x in a)": disjoint_by_loop,
        "not b.isdisjoint(a)": disjoint_by_method,
    },
    "keys missing from another dict": {
        "{k for k in old if k not in new}": removed_by_loop,
        "old.keys() - new.keys()": removed_by_view,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Pairs of spellings that style guides and old performance tips argue about."""

ITEMS = list(range(1000))


def empty_call() -> dict:
    return dict()


def empty_literal() -> dict:
    return {}


def power() -> list[int]:
    return [x**2 for x in ITEMS]


def multiply() -> list[int]:
    return [x * x for x in ITEMS]


def range_len() -> int:
    total = 0
    for i in range(len(ITEMS)):
        total += i * ITEMS[i]
    return total


def enumerate_items() -> int:
    total = 0
    for i, x in enumerate(ITEMS):
        total += i * x
    return total


def equals_none() -> int:
    return sum([x == None for x in ITEMS])  # noqa: E711


def is_none() -> int:
    return sum([x is None for x in ITEMS])


CASES = {
    "empty dict": {"dict()": empty_call, "{}": empty_literal},
    "square": {"x**2": power, "x * x": multiply},
    "index and item": {"range(len(xs))": range_len, "enumerate(xs)": enumerate_items},
    "compare with None": {"x == None": equals_none, "x is None": is_none},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Reduce 10,000 numbers to one value with a loop, a generator expression and a built-in."""

NUMBERS = [i * 0.5 for i in range(10_000)]


def sum_loop() -> float:
    total = 0.0
    for x in NUMBERS:
        total += x
    return total


def sum_generator() -> float:
    return sum(x for x in NUMBERS)


def sum_builtin() -> float:
    return sum(NUMBERS)


def any_loop() -> bool:
    for x in NUMBERS:
        if x < 0:
            return True
    return False


def any_generator() -> bool:
    return any(x < 0 for x in NUMBERS)


def min_builtin() -> bool:
    return min(NUMBERS) < 0


def squares_loop() -> float:
    total = 0.0
    for x in NUMBERS:
        total += x * x
    return total


def squares_generator() -> float:
    return sum(x * x for x in NUMBERS)


def squares_list() -> float:
    return sum([x * x for x in NUMBERS])


CASES = {
    "add them up": {
        "loop": sum_loop,
        "sum(x for x in xs)": sum_generator,
        "sum(xs)": sum_builtin,
    },
    "is any negative? (none is)": {
        "loop with return": any_loop,
        "any(x < 0 for x in xs)": any_generator,
        "min(xs) < 0": min_builtin,
    },
    "sum of squares": {
        "loop": squares_loop,
        "sum(x * x for x in xs)": squares_generator,
        "sum([x * x for x in xs])": squares_list,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

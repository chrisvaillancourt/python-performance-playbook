"""Build a list with a loop, a comprehension or map()."""

ITEMS = list(range(1000))


def double(x: int) -> int:
    return x * 2


def loop() -> list[int]:
    out = []
    for x in ITEMS:
        out.append(x * 2)
    return out


def comprehension() -> list[int]:
    return [x * 2 for x in ITEMS]


def map_lambda() -> list[int]:
    return list(map(lambda x: x * 2, ITEMS))


def loop_call() -> list[str]:
    out = []
    for x in ITEMS:
        out.append(str(x))
    return out


def comprehension_call() -> list[str]:
    return [str(x) for x in ITEMS]


def map_call() -> list[str]:
    return list(map(str, ITEMS))


CASES = {
    "an expression, `x * 2`": {
        "append loop": loop,
        "comprehension": comprehension,
        "map(lambda)": map_lambda,
    },
    "a built-in, `str(x)`": {
        "append loop": loop_call,
        "comprehension": comprehension_call,
        "map(str)": map_call,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

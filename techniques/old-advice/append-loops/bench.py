"""Build a list, a set or a dict with a loop, a comprehension or map()."""

ITEMS = list(range(10_000, 11_000))  # integers up to 1,024 are handled specially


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


def loop_set() -> set[int]:
    out = set()
    for x in ITEMS:
        out.add(x * 2)
    return out


def comprehension_set() -> set[int]:
    return {x * 2 for x in ITEMS}


def loop_dict() -> dict[int, int]:
    out = {}
    for x in ITEMS:
        out[x] = x * 2
    return out


def comprehension_dict() -> dict[int, int]:
    return {x: x * 2 for x in ITEMS}


CASES = {
    "a list of `x * 2`": {
        "append loop": loop,
        "comprehension": comprehension,
        "map(lambda)": map_lambda,
    },
    "a list of `str(x)`": {
        "append loop": loop_call,
        "comprehension": comprehension_call,
        "map(str)": map_call,
    },
    "a set of `x * 2`": {"add loop": loop_set, "comprehension": comprehension_set},
    "a dict of `x * 2`": {"out[x] = ... loop": loop_dict, "comprehension": comprehension_dict},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

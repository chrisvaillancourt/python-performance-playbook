"""Format values into a string, 1,000 times."""

NAMES = [f"user{i}" for i in range(1000)]
COUNT = 42
RATIO = 3.14159


def percent() -> list[str]:
    return ["%s: %d %.2f" % (name, COUNT, RATIO) for name in NAMES]


def format_method() -> list[str]:
    return ["{}: {} {:.2f}".format(name, COUNT, RATIO) for name in NAMES]


def f_string() -> list[str]:
    return [f"{name}: {COUNT} {RATIO:.2f}" for name in NAMES]


def f_string_with_d() -> list[str]:
    return [f"{name}: {COUNT:d} {RATIO:.2f}" for name in NAMES]


def add_strings() -> list[str]:
    return ["/" + name + "/" + name + ".txt" for name in NAMES]


def percent_only_strings() -> list[str]:
    return ["/%s/%s.txt" % (name, name) for name in NAMES]


def join_strings() -> list[str]:
    return ["".join(("/", name, "/", name, ".txt")) for name in NAMES]


def f_string_only_strings() -> list[str]:
    return [f"/{name}/{name}.txt" for name in NAMES]


CASES = {
    "text and numbers": {
        '"%s: %d %.2f" % (...)': percent,
        '"{}: {} {:.2f}".format(...)': format_method,
        'f"{name}: {n} {x:.2f}"': f_string,
        'f"{name}: {n:d} {x:.2f}"': f_string_with_d,
    },
    "five strings": {
        '"/" + name + "/" + name + ".txt"': add_strings,
        '"/%s/%s.txt" % (...)': percent_only_strings,
        '"".join((...))': join_strings,
        'f"/{name}/{name}.txt"': f_string_only_strings,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

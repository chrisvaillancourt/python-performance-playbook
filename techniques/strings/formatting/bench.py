"""Format values into a string, 1,000 times."""

ROWS = [(f"user{i}", 1000 + i * 37, i * 0.731) for i in range(1000)]
PAIRS = [(f"user{i}", f"file{i}") for i in range(1000)]


def percent() -> list[str]:
    return ["%s: %d %.2f" % (name, n, x) for name, n, x in ROWS]


def format_method() -> list[str]:
    return ["{}: {} {:.2f}".format(name, n, x) for name, n, x in ROWS]


def f_string() -> list[str]:
    return [f"{name}: {n} {x:.2f}" for name, n, x in ROWS]


def f_string_with_d() -> list[str]:
    return [f"{name}: {n:d} {x:.2f}" for name, n, x in ROWS]


def add_two() -> list[str]:
    return [a + b for a, b in PAIRS]


def f_string_two() -> list[str]:
    return [f"{a}{b}" for a, b in PAIRS]


def add_three() -> list[str]:
    return [a + "/" + b for a, b in PAIRS]


def f_string_three() -> list[str]:
    return [f"{a}/{b}" for a, b in PAIRS]


def add_five() -> list[str]:
    return ["/" + a + "/" + b + ".txt" for a, b in PAIRS]


def percent_five() -> list[str]:
    return ["/%s/%s.txt" % (a, b) for a, b in PAIRS]


def join_five() -> list[str]:
    return ["".join(("/", a, "/", b, ".txt")) for a, b in PAIRS]


def f_string_five() -> list[str]:
    return [f"/{a}/{b}.txt" for a, b in PAIRS]


CASES = {
    "text and numbers": {
        '"%s: %d %.2f" % (...)': percent,
        '"{}: {} {:.2f}".format(...)': format_method,
        'f"{name}: {n} {x:.2f}"': f_string,
        'f"{name}: {n:d} {x:.2f}"': f_string_with_d,
    },
    "two strings": {"a + b": add_two, 'f"{a}{b}"': f_string_two},
    "three strings": {'a + "/" + b': add_three, 'f"{a}/{b}"': f_string_three},
    "five strings": {
        '"/" + a + "/" + b + ".txt"': add_five,
        '"/%s/%s.txt" % (...)': percent_five,
        '"".join((...))': join_five,
        'f"/{a}/{b}.txt"': f_string_five,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

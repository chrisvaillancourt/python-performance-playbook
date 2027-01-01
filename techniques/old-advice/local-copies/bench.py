"""Read a global, a built-in or a module's function 1,000 times, directly or through a local."""

import math
from math import sqrt as imported_sqrt

ITEMS = range(1000)
VALUES = [i * 0.37 for i in ITEMS]
WORDS = [f"word{i}" for i in ITEMS]
SCALE = 3


def read_global() -> int:
    total = 0
    for item in ITEMS:
        total += item * SCALE
    return total


def copy_global() -> int:
    scale = SCALE
    total = 0
    for item in ITEMS:
        total += item * scale
    return total


def call_builtin() -> int:
    total = 0
    for word in WORDS:
        total += len(word)
    return total


def copy_builtin() -> int:
    local_len = len
    total = 0
    for word in WORDS:
        total += local_len(word)
    return total


def call_through_module() -> float:
    total = 0.0
    for value in VALUES:
        total += math.sqrt(value)
    return total


def call_imported_name() -> float:
    total = 0.0
    for value in VALUES:
        total += imported_sqrt(value)
    return total


def copy_function() -> float:
    sqrt = math.sqrt
    total = 0.0
    for value in VALUES:
        total += sqrt(value)
    return total


CASES = {
    "a number": {"x * SCALE": read_global, "scale = SCALE before the loop": copy_global},
    "a built-in": {"len(x)": call_builtin, "_len = len before the loop": copy_builtin},
    "a module's function": {
        "math.sqrt(x)": call_through_module,
        "from math import sqrt at the top": call_imported_name,
        "sqrt = math.sqrt before the loop": copy_function,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

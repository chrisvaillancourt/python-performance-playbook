"""Two reasons why the JIT can lose: much hot code, and dict[key].

The first case calls 1 to 300 copies of one function. Every copy has its own call site and sees one
type. The second does one operation for each of 2,000 keys.
"""

from collections.abc import Callable
from functools import cache

BUILDS = ["gil", "jit"]
CALLS = 6000
NUMBERS = list(range(20))
KEYS = [i % 200 for i in range(2000)]
PRICES = {i: i for i in range(200)}
LIST = list(range(200))
COPY = """
def total_{i}(numbers):
    total = 0
    for number in numbers:
        total += number * 3
    return total
"""


@cache
def make_caller(copies: int) -> Callable[[list[int]], None]:
    source = [COPY.format(i=i) for i in range(copies)]
    source += ["def call_each(numbers):\n", *[f"    total_{i}(numbers)\n" for i in range(copies)]]
    namespace: dict[str, Callable] = {}
    exec("".join(source), namespace)
    return namespace["call_each"]


def call_copies(copies: int) -> int:
    call_each = make_caller(copies)
    for _ in range(CALLS // copies):
        call_each(NUMBERS)
    return CALLS


def read_dict() -> int:
    prices, total = PRICES, 0
    for key in KEYS:
        total += prices[key]
    return total


def get_from_dict() -> int:
    prices, total = PRICES, 0
    for key in KEYS:
        total += prices.get(key)  # ty: ignore[unsupported-operator]
    return total


def test_key() -> int:
    prices, total = PRICES, 0
    for key in KEYS:
        if key in prices:
            total += 1
    return total


def write_dict() -> int:
    prices = {}
    for key in KEYS:
        prices[key] = key
    return len(prices)


def read_list() -> int:
    prices, total = LIST, 0
    for key in KEYS:
        total += prices[key]
    return total


CASES = {
    "the same work in more functions": {
        f"{copies:,} hot function{'s' * (copies > 1)}": lambda copies=copies: call_copies(copies)
        for copies in (1, 10, 30, 100, 300)
    },
    "2,000 dict and list operations": {
        "total += d[key]": read_dict,
        "total += d.get(key)": get_from_dict,
        "if key in d": test_key,
        "d[key] = value": write_dict,
        "total += list[i]": read_list,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner(processes=6, warmups=20)  # Lets the JIT finish compiling.
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

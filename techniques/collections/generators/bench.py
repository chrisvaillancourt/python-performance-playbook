"""Pass values on as a list or as a generator expression."""

from collections.abc import Callable
from functools import partial

MEASURE_MEMORY = True
COUNT = 100_000


def sum_list(count: int) -> int:
    return sum([x * 3 for x in range(count)])


def sum_generator(count: int) -> int:
    return sum(x * 3 for x in range(count))


def sum_variants(count: int) -> dict[str, Callable[[], int]]:
    return {
        "sum([...])": partial(sum_list, count),
        "sum(...)": partial(sum_generator, count),
    }


def join_list() -> int:
    return len(",".join([str(x) for x in range(COUNT)]))


def join_generator() -> int:
    return len(",".join(str(x) for x in range(COUNT)))


def list_comprehension() -> int:
    return len([x * 3 for x in range(COUNT)])


def list_of_generator() -> int:
    return len(list(x * 3 for x in range(COUNT)))


CASES = {
    "sum of 10": sum_variants(10),
    "sum of 100,000": sum_variants(COUNT),
    "sum of 5,000,000": sum_variants(5_000_000),
    "str.join of 100,000": {'",".join([...])': join_list, '",".join(...)': join_generator},
    "make a list of 100,000": {"[...]": list_comprehension, "list(...)": list_of_generator},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

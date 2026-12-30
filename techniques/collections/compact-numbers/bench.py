"""Hold 100,000 floats as a list of objects or as packed 8-byte values."""

from array import array

MEASURE_MEMORY = True
COUNT = 100_000
AS_LIST = [i * 0.5 for i in range(COUNT)]
AS_ARRAY = array("d", AS_LIST)


def build_list() -> int:
    return len([i * 0.5 for i in range(COUNT)])


def build_array() -> int:
    return len(array("d", (i * 0.5 for i in range(COUNT))))


def sum_list() -> float:
    return sum(AS_LIST)


def sum_array() -> float:
    return sum(AS_ARRAY)


def loop_list() -> float:
    total = 0.0
    for x in AS_LIST:
        total += x * 2
    return total


def loop_array() -> float:
    total = 0.0
    for x in AS_ARRAY:
        total += x * 2
    return total


CASES = {
    "build": {"list": build_list, 'array("d")': build_array},
    "sum()": {"list": sum_list, 'array("d")': sum_array},
    "loop": {"list": loop_list, 'array("d")': loop_array},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

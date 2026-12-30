"""Pass 100,000 values on as a list or as a generator expression."""

MEASURE_MEMORY = True
COUNT = 100_000


def sum_list() -> int:
    return sum([x * 3 for x in range(COUNT)])


def sum_generator() -> int:
    return sum(x * 3 for x in range(COUNT))


def join_list() -> int:
    return len(",".join([str(x) for x in range(COUNT)]))


def join_generator() -> int:
    return len(",".join(str(x) for x in range(COUNT)))


def list_comprehension() -> int:
    return len([x * 3 for x in range(COUNT)])


def list_of_generator() -> int:
    return len(list(x * 3 for x in range(COUNT)))


CASES = {
    "sum": {"sum([...])": sum_list, "sum(...)": sum_generator},
    "str.join": {'",".join([...])': join_list, '",".join(...)': join_generator},
    "make a list": {"[...]": list_comprehension, "list(...)": list_of_generator},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

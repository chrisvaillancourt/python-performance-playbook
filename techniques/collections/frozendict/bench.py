"""Use a ten-item mapping of options as a cache key, read from it, and copy it."""

from types import MappingProxyType

OPTIONS = {f"option{i}": i for i in range(10)}
FROZEN = frozendict(OPTIONS)
EQUAL = frozendict(OPTIONS)  # equal to the stored key, but another object
PROXY = MappingProxyType(OPTIONS)
RESULTS_BY_TUPLE = {tuple(sorted(OPTIONS.items())): "result"}
RESULTS_BY_SET = {frozenset(OPTIONS.items()): "result"}
RESULTS_BY_DICT = {FROZEN: "result"}


def key_from_sorted_tuple() -> str:
    return RESULTS_BY_TUPLE[tuple(sorted(OPTIONS.items()))]


def key_from_frozenset() -> str:
    return RESULTS_BY_SET[frozenset(OPTIONS.items())]


def key_from_new_frozendict() -> str:
    return RESULTS_BY_DICT[frozendict(OPTIONS)]


def key_from_kept_frozendict() -> str:
    return RESULTS_BY_DICT[FROZEN]


def key_from_equal_frozendict() -> str:
    return RESULTS_BY_DICT[EQUAL]


def read_dict() -> int:
    options = OPTIONS
    total = 0
    for _ in range(1000):
        total += options["option7"]
    return total


def read_frozendict() -> int:
    options = FROZEN
    total = 0
    for _ in range(1000):
        total += options["option7"]
    return total


def read_proxy() -> int:
    options = PROXY
    total = 0
    for _ in range(1000):
        total += options["option7"]
    return total


def copy_dict() -> int:
    return len(dict(OPTIONS))


def copy_frozendict() -> int:
    return len(frozendict(FROZEN))


CASES = {
    "look up a cached result": {
        "tuple(sorted(d.items()))": key_from_sorted_tuple,
        "frozenset(d.items())": key_from_frozenset,
        "frozendict(d)": key_from_new_frozendict,
        "a frozendict you kept, equal to the key": key_from_equal_frozendict,
        "a frozendict you kept, the same object": key_from_kept_frozendict,
    },
    "1,000 reads": {
        "dict": read_dict,
        "MappingProxyType": read_proxy,
        "frozendict": read_frozendict,
    },
    "defensive copy": {"dict(d)": copy_dict, "frozendict(fd)": copy_frozendict},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

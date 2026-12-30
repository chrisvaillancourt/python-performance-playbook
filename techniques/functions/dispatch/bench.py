"""Pick one of six results by name, 1,000 times."""

from collections.abc import Callable


def with_if(name: str) -> int:
    if name == "create":
        return 1
    elif name == "read":
        return 2
    elif name == "update":
        return 3
    elif name == "delete":
        return 4
    elif name == "list":
        return 5
    elif name == "watch":
        return 6
    return 0


def with_match(name: str) -> int:
    match name:
        case "create":
            return 1
        case "read":
            return 2
        case "update":
            return 3
        case "delete":
            return 4
        case "list":
            return 5
        case "watch":
            return 6
    return 0


TABLE = {"create": 1, "read": 2, "update": 3, "delete": 4, "list": 5, "watch": 6}


def with_dict(name: str) -> int:
    return TABLE.get(name, 0)


def run(pick: Callable[[str], int], names: list[str]) -> Callable[[], int]:
    def repeat() -> int:
        total = 0
        for name in names:
            total += pick(name)
        return total

    return repeat


def make_variants(names: list[str]) -> dict[str, Callable[[], int]]:
    return {
        "if / elif": run(with_if, names),
        "match": run(with_match, names),
        "dict.get()": run(with_dict, names),
    }


MIXED = ["create", "watch", "read", "list", "delete", "update", "watch", "create", "list", "read"]
CASES = {
    "always the first": make_variants(["create"] * 1000),
    "always the last": make_variants(["watch"] * 1000),
    "mixed": make_variants(MIXED * 100),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

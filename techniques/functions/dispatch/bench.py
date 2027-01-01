"""Pick one of six or thirty results by name, 1,000 times.

Mixed names come from fifty lists in turn. The processor learns the order of a list that comes again
and again, and then guesses the right branch of a long chain.
"""

import random
from collections.abc import Callable
from itertools import cycle
from typing import Any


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
    return TABLE[name]


def with_get(name: str) -> int:
    return TABLE.get(name, 0)


SIX = list(TABLE)
NOUNS = ["user", "order", "team", "file", "token"]
THIRTY = {f"{verb}_{noun}": i for i, (noun, verb) in enumerate((n, v) for n in NOUNS for v in SIX)}


def with_dict_of_thirty(name: str) -> int:
    return THIRTY[name]


def make_handler(number: int) -> Callable[[int], int]:
    """Write a function of its own for each name, as a program would have them."""
    namespace: dict[str, Any] = {}
    exec(f"def handle(value):\n    return value + {number}", namespace)
    return namespace["handle"]


HANDLERS = {name: make_handler(i) for names in (SIX, THIRTY) for i, name in enumerate(names)}


def with_handlers(name: str, value: int) -> int:
    return HANDLERS[name](value)


def write_chain(names: list[str], parameters: str, result: str) -> Callable[..., int]:
    """Write a function like `with_if`, because thirty branches are too many to read."""
    lines = [f"def pick({parameters}):"]
    for i, name in enumerate(names):
        keyword = "elif" if i else "if"
        lines += [f"    {keyword} name == {name!r}:", f"        return {result.format(i, name)}"]
    namespace: dict[str, Any] = {f"handle_{name}": HANDLERS[name] for name in names}
    exec("\n".join(lines), namespace)
    return namespace["pick"]


def run(pick: Callable[[str], int], lists: list[list[str]]) -> Callable[[], int]:
    turns = cycle(lists)

    def repeat() -> int:
        total = 0
        for name in next(turns):
            total += pick(name)
        return total

    return repeat


def run_on_line(pick: Callable[[str], int], lists: list[list[str]]) -> Callable[[], int]:
    """Cut the names out of a text. So they are new strings, and their hash isn't known yet."""
    turns = cycle([" ".join(names) for names in lists])

    def repeat() -> int:
        total = 0
        for name in next(turns).split():
            total += pick(name)
        return total

    return repeat


def run_with_value(pick: Callable[[str, int], int], lists: list[list[str]]) -> Callable[[], int]:
    turns = cycle(lists)

    def repeat() -> int:
        total = 0
        for name in next(turns):
            total += pick(name, 7)
        return total

    return repeat


random_source = random.Random(1)
MIXED = [random_source.choices(SIX, k=1000) for _ in range(50)]
MIXED_THIRTY = [random_source.choices(list(THIRTY), k=1000) for _ in range(50)]
CASES = {
    "six names, always the first": {
        "if / elif": run(with_if, [["create"] * 1000]),
        "TABLE[name]": run(with_dict, [["create"] * 1000]),
    },
    "six names, always the last": {
        "if / elif": run(with_if, [["watch"] * 1000]),
        "TABLE[name]": run(with_dict, [["watch"] * 1000]),
    },
    "six names, mixed": {
        "if / elif": run(with_if, MIXED),
        "match": run(with_match, MIXED),
        "TABLE[name]": run(with_dict, MIXED),
        "TABLE.get(name, 0)": run(with_get, MIXED),
    },
    "six names, cut out of a line": {
        "if / elif": run_on_line(with_if, MIXED),
        "TABLE[name]": run_on_line(with_dict, MIXED),
    },
    "six names, each with its own code": {
        "if / elif with the code": run_with_value(
            write_chain(SIX, "name, value", "value + {0}"), MIXED
        ),
        "if / elif with function calls": run_with_value(
            write_chain(SIX, "name, value", "handle_{1}(value)"), MIXED
        ),
        "HANDLERS[name](value)": run_with_value(with_handlers, MIXED),
    },
    "thirty names": {
        "if / elif": run(write_chain(list(THIRTY), "name", "{0}"), MIXED_THIRTY),
        "TABLE[name]": run(with_dict_of_thirty, MIXED_THIRTY),
    },
    "thirty names, each with its own code": {
        "if / elif with the code": run_with_value(
            write_chain(list(THIRTY), "name, value", "value + {0}"), MIXED_THIRTY
        ),
        "HANDLERS[name](value)": run_with_value(with_handlers, MIXED_THIRTY),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

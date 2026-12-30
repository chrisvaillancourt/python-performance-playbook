"""Print how much work four threads get done against one, by kind of object and way to reach it.

    uv run --no-project -p 3.15t matrix.py

Each thread does the same number of reads, so 4.0 is perfect. Below 1.0, one thread alone would
have done more.
"""

import enum
import json
import threading
import time
from collections.abc import Callable
from types import ModuleType

READS = 1_500_000
THREADS = 4


class Point:
    pass


class Holder:
    value: object


def function() -> None:
    pass


# Every cell of the table gets a new object, because reading one can change how it is counted.
KINDS: dict[str, Callable[[], object]] = {
    "`None`": lambda: None,
    "`int` up to 1,024": lambda: int("7"),
    "larger `int`": lambda: int("5000"),
    "`float`": lambda: float("2.5"),
    "`str` made at run time": lambda: " ".join(["a", "b"]),
    "tuple of plain values": lambda: tuple(json.loads('["a", 5000]')),
    "`frozenset` of plain values": lambda: frozenset(json.loads('["a", 5000]')),
    "`list`": lambda: [1],
    "`dict`": lambda: {"a": 1},
    "instance": Point,
    "enum member": lambda: next(iter(enum.Enum("Color", ["RED"]))),
    "function": lambda: function,
    "class": lambda: type("Local", (), {}),
    "module": lambda: ModuleType("module"),
    "function made in a function": lambda: lambda: None,
}


def put_in_module(value: object) -> ModuleType:
    module = ModuleType("module")
    module.value = value  # ty: ignore[missing-attribute]
    return module


def put_in_instance(value: object) -> Holder:
    holder = Holder()
    holder.value = value
    return holder


# The expression that each thread evaluates, and how to make the `x` in it.
PATHS: dict[str, tuple[str, Callable[[object], object]]] = {
    "`items[0]`, a list": ("x[0]", lambda value: [value]),
    "`d[key]`": ("x['key']", lambda value: {"key": value}),
    "`items[0]`, a tuple": ("x[0]", lambda value: (value,)),
    "`self.value`": ("x.value", put_in_instance),
    "`module.value`": ("x.value", put_in_module),
    "global": ("VALUE", lambda value: None),
    "closure": ("value", lambda value: None),
    "local": ("x", lambda value: value),
}


def make_reader(expression: str, value: object) -> Callable[[object], None]:
    """Return a function that evaluates the expression ten times in each round of a loop."""
    lines = [f"            {expression}\n" for _ in range(10)]
    source = "def outer(value):\n    def read(x):\n        for _ in range(ROUNDS):\n"
    namespace = {"VALUE": value, "ROUNDS": READS // 10}
    exec(f"{source}{''.join(lines)}    return read\n", namespace)
    return namespace["outer"](value)  # ty: ignore[not-callable]


def seconds(read: Callable[[object], None], x: object, threads: int) -> float:
    """Return the best of three times from the first start to the last end."""
    spans: list[tuple[float, float]] = []
    results = []

    def job(ready: threading.Barrier) -> None:
        ready.wait()
        start = time.perf_counter()
        read(x)
        spans.append((start, time.perf_counter()))

    for _ in range(3):
        spans.clear()
        ready = threading.Barrier(threads)
        workers = [threading.Thread(target=job, args=(ready,)) for _ in range(threads)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        results.append(max(end for _, end in spans) - min(start for start, _ in spans))
    return min(results)


def main() -> None:
    print("|", " | ".join(["The object", *PATHS]), "|")
    print("|---" * (len(PATHS) + 1) + "|")
    for kind, make in KINDS.items():
        cells = []
        for expression, wrap in PATHS.values():
            value = make()
            read, x = make_reader(expression, value), wrap(value)
            cells.append(f"{seconds(read, x, 1) * THREADS / seconds(read, x, THREADS):.1f}")
        print("|", " | ".join([kind, *cells]), "|", flush=True)


if __name__ == "__main__":
    main()

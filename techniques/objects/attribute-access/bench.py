"""Read and write one attribute of 1,000 objects through different kinds of class."""

from collections.abc import Callable
from functools import cached_property
from typing import Any


class Plain:
    def __init__(self) -> None:
        self.x = 1


class Slotted:
    __slots__ = ("x",)

    def __init__(self) -> None:
        self.x = 1


class WithProperty:
    def __init__(self) -> None:
        self._x = 1

    @property
    def x(self) -> int:
        return self._x

    @x.setter
    def x(self, value: int) -> None:
        self._x = value


class WithCachedProperty:
    def __init__(self) -> None:
        self._x = 1

    @cached_property
    def x(self) -> int:
        return self._x


class WithGetattr:
    def __init__(self) -> None:
        self._data = {"x": 1}

    def __getattr__(self, name: str) -> int:
        return self._data[name]


def after_vars() -> Plain:
    """Return an object that something has asked for its dictionary, as `vars(obj)` does."""
    item = Plain()
    vars(item)
    return item


def reader(kind: Callable[[], Any]) -> Callable[[], int]:
    items = [kind() for _ in range(1000)]
    for item in items:
        item.x  # noqa: B018  # The first read of a cached property computes the value.

    def read() -> int:
        total = 0
        for item in items:
            total += item.x
        return total

    return read


def writer(kind: Callable[[], Any]) -> Callable[[], int]:
    items = [kind() for _ in range(1000)]

    def write() -> int:
        for item in items:
            item.x = 2
        return items[0].x

    return write


CASES = {
    "read": {
        "plain attribute": reader(Plain),
        "__slots__": reader(Slotted),
        "@property": reader(WithProperty),
        "@cached_property, computed before": reader(WithCachedProperty),
        "plain attribute, after vars(obj)": reader(after_vars),
        "__getattr__": reader(WithGetattr),
    },
    "write": {
        "plain attribute": writer(Plain),
        "__slots__": writer(Slotted),
        "@property": writer(WithProperty),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

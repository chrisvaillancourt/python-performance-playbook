"""Create 1,000 small records and keep them all."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, NamedTuple

MEASURE_MEMORY = True


class Plain:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


@dataclass
class Data:
    x: int
    y: int


@dataclass(slots=True)
class SlottedData:
    x: int
    y: int


@dataclass(slots=True, frozen=True)
class FrozenData:
    x: int
    y: int


class Named(NamedTuple):
    x: int
    y: int


def make(kind: Callable[[int, int], Any]) -> Callable[[], int]:
    def create() -> int:
        return len([kind(i, i) for i in range(1000)])

    return create


def make_dicts() -> int:
    return len([{"x": i, "y": i} for i in range(1000)])


def make_tuples() -> int:
    return len([(i, i) for i in range(1000)])


VARIANTS = {
    "class": make(Plain),
    "@dataclass": make(Data),
    "@dataclass(slots=True)": make(SlottedData),
    "@dataclass(slots=True, frozen=True)": make(FrozenData),
    "NamedTuple": make(Named),
    "dict": make_dicts,
    "tuple": make_tuples,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

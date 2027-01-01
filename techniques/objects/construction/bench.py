# /// script
# dependencies = ["msgspec>=0.23"]
# ///
"""Create small records and keep them all."""

from collections.abc import Callable
from dataclasses import dataclass, make_dataclass
from typing import Any, NamedTuple

import msgspec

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


class FrozenStruct(msgspec.Struct, frozen=True):
    x: int
    y: int


class Named(NamedTuple):
    x: int
    y: int


TEN_FIELDS = [f"field{i}" for i in range(10)]
Wide = make_dataclass("Wide", TEN_FIELDS)
SlottedWide = make_dataclass("SlottedWide", TEN_FIELDS, slots=True)


def make(kind: Callable[[int, int], Any], count: int) -> Callable[[], int]:
    def create() -> int:
        return len([kind(i, i) for i in range(count)])

    return create


def make_wide(kind: Callable[..., Any]) -> Callable[[], int]:
    def create() -> int:
        return len([kind(i, i, i, i, i, i, i, i, i, i) for i in range(1000)])

    return create


def make_dicts() -> int:
    return len([{"x": i, "y": i} for i in range(1000)])


def make_tuples() -> int:
    return len([(i, i) for i in range(1000)])


CASES = {
    "1,000 records, two fields": {
        "class": make(Plain, 1000),
        "@dataclass": make(Data, 1000),
        "@dataclass(slots=True)": make(SlottedData, 1000),
        "@dataclass(slots=True, frozen=True)": make(FrozenData, 1000),
        "msgspec.Struct, frozen=True": make(FrozenStruct, 1000),
        "NamedTuple": make(Named, 1000),
        "dict": make_dicts,
        "tuple": make_tuples,
    },
    "1,000 records, ten fields": {
        "@dataclass": make_wide(Wide),
        "@dataclass(slots=True)": make_wide(SlottedWide),
    },
    "300,000 records, two fields": {
        "class": make(Plain, 300_000),
        "@dataclass(slots=True)": make(SlottedData, 300_000),
        "@dataclass(slots=True, frozen=True)": make(FrozenData, 300_000),
        "msgspec.Struct, frozen=True": make(FrozenStruct, 300_000),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

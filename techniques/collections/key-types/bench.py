"""Look up 1,000 prices by country and product, with different types of keys."""

import json
from collections.abc import Callable, Hashable
from dataclasses import dataclass
from typing import NamedTuple

COUNTRIES = ["CA", "DE", "FR", "GB", "JP", "US"]
PAIRS = [(COUNTRIES[i % 6], f"SKU-{i * 7}") for i in range(1000)]
# What a file would give: equal strings, but other objects, so they have to be compared. Python
# remembers their hash after the first lookup. Those that are split from LINES have none yet.
WANTED: list[tuple[str, str]] = [(country, sku) for country, sku in json.loads(json.dumps(PAIRS))]
LINES = [f"{country},{sku}" for country, sku in PAIRS]


@dataclass(frozen=True)
class Frozen:
    country: str
    sku: str


class Named(NamedTuple):
    country: str
    sku: str


def existing_keys(make: Callable[[str, str], Hashable]) -> Callable[[], int]:
    """Use the same key objects again and again. A tuple then remembers its hash."""
    table = {make(*pair): i for i, pair in enumerate(PAIRS)}
    keys = [make(*pair) for pair in WANTED]
    return lambda: sum([table[key] for key in keys])


def split_lines() -> list[list[str]]:
    return [line.split(",") for line in LINES]


def make_and_look_up(rows: Callable[[], list]) -> dict[str, Callable[[], int]]:
    return {
        "(country, sku), a tuple": lambda: sum([TUPLES[country, sku] for country, sku in rows()]),
        "NamedTuple": lambda: sum([NAMED[Named(country, sku)] for country, sku in rows()]),
        "@dataclass(frozen=True)": lambda: sum(
            [FROZEN[Frozen(country, sku)] for country, sku in rows()]
        ),
        "PRICES[country][sku], nested dicts": lambda: sum(
            [NESTED[country][sku] for country, sku in rows()]
        ),
    }


CASES = {
    "make a key, look it up": make_and_look_up(lambda: WANTED),
    "split a line, make a key, look it up": make_and_look_up(split_lines),
    "look up with a key that exists": {
        "tuple": existing_keys(lambda country, sku: (country, sku)),
        "NamedTuple": existing_keys(Named),
        "@dataclass(frozen=True)": existing_keys(Frozen),
    },
}
TUPLES = {pair: i for i, pair in enumerate(PAIRS)}
NAMED = {Named(*pair): i for i, pair in enumerate(PAIRS)}
FROZEN = {Frozen(*pair): i for i, pair in enumerate(PAIRS)}
NESTED: dict[str, dict[str, int]] = {country: {} for country in COUNTRIES}
for i, (country, sku) in enumerate(PAIRS):
    NESTED[country][sku] = i

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

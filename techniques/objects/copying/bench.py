# /// script
# dependencies = ["copium>=0.1.2"]
# ///
"""Copy nested data so that changing the copy leaves the original alone."""

import copy
import json
import pickle
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import copium


def from_json(value: Any) -> Any:
    """Return data with strings of its own, like data that was read from a file."""
    return json.loads(json.dumps(value))


RECORDS: list[dict[str, Any]] = from_json(
    [
        {"id": i, "name": f"user{i}", "score": i * 0.5, "tags": [f"a{i}", f"b{i}"], "active": True}
        for i in range(100)
    ]
)
TEXTS: list[dict[str, Any]] = from_json(
    [{"id": i, "text": f"{i} " + "word " * 4000, "tags": [f"a{i}", f"b{i}"]} for i in range(100)]
)
SETTINGS = from_json(
    {
        "database": {"host": "localhost", "port": 5432, "options": {"timeout": 3, "ssl": True}},
        "log": {"level": "INFO", "files": ["app.log", "error.log"]},
    }
)


@dataclass
class Order:
    id: int
    customer: str
    items: list[str]


ORDERS = [Order(i, f"customer{i}", [f"a{i}", f"b{i}"]) for i in range(100)]


def copy_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**record, "tags": record["tags"].copy()} for record in records]


def copy_settings() -> dict[str, Any]:
    database, log = SETTINGS["database"], SETTINGS["log"]
    return {
        "database": {**database, "options": database["options"].copy()},
        "log": {**log, "files": log["files"].copy()},
    }


def copy_orders() -> list[Order]:
    return [Order(order.id, order.customer, order.items.copy()) for order in ORDERS]


def make_variants(data: Any, by_hand: Callable[[], Any]) -> dict[str, Callable[[], Any]]:
    return {
        "copy.deepcopy": lambda: copy.deepcopy(data),
        "by hand": by_hand,
        "copium.deepcopy": lambda: copium.deepcopy(data),
        "pickle round trip": lambda: pickle.loads(pickle.dumps(data)),
    }


CASES = {
    "100 records": make_variants(RECORDS, lambda: copy_records(RECORDS)),
    "100 records with 20 kB of text": make_variants(TEXTS, lambda: copy_records(TEXTS)),
    "100 dataclass instances": make_variants(ORDERS, copy_orders),
    "one small settings dict": make_variants(SETTINGS, copy_settings),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

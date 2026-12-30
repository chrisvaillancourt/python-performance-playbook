"""Copy 100 nested records so that changing the copy leaves the original alone."""

import copy
import json
import pickle
from typing import Any

RECORDS: list[dict[str, Any]] = [
    {"id": i, "name": f"user{i}", "score": i * 0.5, "tags": ["a", "b"], "active": i % 2 == 0}
    for i in range(100)
]


def deepcopy() -> list[dict]:
    return copy.deepcopy(RECORDS)


def pickle_round_trip() -> list[dict]:
    return pickle.loads(pickle.dumps(RECORDS))


def json_round_trip() -> list[dict]:
    return json.loads(json.dumps(RECORDS))


def by_hand() -> list[dict]:
    return [{**record, "tags": record["tags"].copy()} for record in RECORDS]


VARIANTS = {
    "copy.deepcopy(records)": deepcopy,
    "pickle round trip": pickle_round_trip,
    "json round trip": json_round_trip,
    "comprehension that knows the shape": by_hand,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

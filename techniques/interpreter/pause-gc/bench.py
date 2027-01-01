"""Load many container objects, and collect garbage next to a large live heap."""

import gc
import json
from collections.abc import Callable
from functools import cache, partial

type Load = Callable[[], list]


def build() -> list[dict]:
    return [{"id": i, "tags": [i]} for i in range(50_000)]


def make_json(count: int) -> str:
    return json.dumps([{"id": i, "name": f"user {i}", "tags": ["a", str(i)]} for i in range(count)])


def gc_on(load: Load) -> int:
    return len(load())


def gc_off(load: Load) -> int:
    """Drops the records before the collector is back, so it never looks at them."""
    gc.disable()
    try:
        return len(load())
    finally:
        gc.enable()


def gc_off_then_freeze(load: Load) -> int:
    gc.disable()
    try:
        records = load()
    finally:
        gc.enable()
    gc.collect()
    gc.freeze()
    return len(records)


@cache
def live_heap() -> list[list[int]]:
    """Objects that stay alive, such as a loaded model or configuration."""
    return [[i] for i in range(500_000)]


def collect() -> int:
    live_heap()
    gc.collect()
    return len(live_heap())


def collect_frozen() -> int:
    live_heap()
    if not gc.get_freeze_count():
        gc.collect()
        gc.freeze()
    gc.collect()
    return len(live_heap())


def make_variants(load: Load) -> dict[str, Callable[[], int]]:
    return {
        "gc on": partial(gc_on, load),
        "gc.disable()": partial(gc_off, load),
        "gc.disable(), then collect and freeze": partial(gc_off_then_freeze, load),
    }


CASES = {
    "build 50,000 records": make_variants(build),
    "json.loads, 50,000 records": make_variants(partial(json.loads, make_json(50_000))),
    "json.loads, 1,000 records": make_variants(partial(json.loads, make_json(1000))),
    "collect with 500,000 live lists": {
        "gc.collect()": collect,
        "after gc.freeze()": collect_frozen,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

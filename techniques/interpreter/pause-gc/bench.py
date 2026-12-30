"""Build many container objects, and collect garbage next to a large live heap."""

import gc
from functools import cache


def build() -> list[dict]:
    return [{"id": i, "tags": [i]} for i in range(50_000)]


def gc_on() -> int:
    return len(build())


def gc_off() -> int:
    gc.disable()
    try:
        return len(build())
    finally:
        gc.enable()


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


CASES = {
    "build 50,000 records": {"gc on": gc_on, "gc.disable()": gc_off},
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

"""Call pure functions of different cost, with and without a cache."""

from collections.abc import Callable
from functools import cache, lru_cache


def tiny(x: int) -> int:
    return x * x + 1


def small(x: int) -> int:
    total = 0
    for i in range(10):
        total += x * i
    return total


def hits(func: Callable[[int], int]) -> Callable[[], int]:
    """Call with ten different arguments, over and over."""

    def call() -> int:
        total = 0
        for i in range(1000):
            total += func(i % 10)
        return total

    return call


def misses(func: Callable[[int], int]) -> Callable[[], int]:
    """Call with an argument that hasn't been seen since the cache was emptied."""

    def call() -> int:
        getattr(func, "cache_clear", int)()
        total = 0
        for i in range(1000):
            total += func(i)
        return total

    return call


CASES = {
    "`x * x + 1`, all hits": {"no cache": hits(tiny), "@cache": hits(cache(tiny))},
    "ten-step loop, all hits": {
        "no cache": hits(small),
        "@cache": hits(cache(small)),
        "@lru_cache(maxsize=128)": hits(lru_cache(maxsize=128)(small)),
    },
    "ten-step loop, all misses": {
        "no cache": misses(small),
        "@cache": misses(cache(small)),
        "@lru_cache(maxsize=128)": misses(lru_cache(maxsize=128)(small)),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

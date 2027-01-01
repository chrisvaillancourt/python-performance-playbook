"""Call pure functions of different cost, with and without a cache, in one thread and in four."""

import threading
from collections.abc import Callable
from functools import cache, lru_cache

THREADS = 4


def tiny(x: int) -> int:
    return x * x + 1


def small(x: int) -> int:
    total = 0
    for i in range(10):
        total += x * i
    return total


def first(x: int, y: int = 1) -> int:
    return x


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


def hits_two_arguments() -> int:
    total = 0
    for i in range(1000):
        total += cached_first(i % 10, 2)
    return total


def hits_keyword() -> int:
    total = 0
    for i in range(1000):
        total += cached_first(i % 10, y=2)
    return total


cached_first = cache(first)


def in_threads(functions: list[Callable[[int], int]]) -> Callable[[], int]:
    """Give each thread one of the functions, and let it make 20,000 calls."""

    def work(func: Callable[[int], int], totals: list[int]) -> None:
        call = hits(func)
        totals.append(sum([call() for _ in range(20)]))

    def run() -> int:
        totals: list[int] = []
        threads = [threading.Thread(target=work, args=(func, totals)) for func in functions]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return sum(totals)

    return run


CASES = {
    "`x * x + 1`, all hits": {"no cache": hits(tiny), "@cache": hits(cache(tiny))},
    "ten-step loop, all hits": {
        "no cache": hits(small),
        "@cache": hits(cache(small)),
        "@lru_cache(maxsize=128)": hits(lru_cache(maxsize=128)(small)),
    },
    "ten-step loop, all misses": {"no cache": misses(small), "@cache": misses(cache(small))},
    "a hit, by its arguments": {
        "one integer": hits(cached_first),
        "two arguments": hits_two_arguments,
        "one argument and a keyword": hits_keyword,
    },
    "ten-step loop, hits in four threads": {
        "no cache": in_threads([small] * THREADS),
        "one @cache for all threads": in_threads([cache(small)] * THREADS),
        "a @cache for each thread": in_threads([cache(small) for _ in range(THREADS)]),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

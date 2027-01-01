"""Ask for 1,000 values that come from a cache or, when they aren't there, from the event loop."""

import asyncio
from collections.abc import Callable, Coroutine
from functools import partial
from typing import Any

KEYS = range(1000)
type Cache = dict[int, int]


async def load(key: int) -> int:
    await asyncio.sleep(0)  # Waits for one round of the event loop, the shortest wait there is.
    return key


async def fetch(cache: Cache, key: int) -> int:
    if key in cache:
        return cache[key]
    return await load(key)


async def gather(cache: Cache) -> int:
    return sum(await asyncio.gather(*[fetch(cache, key) for key in KEYS]))


async def gather_eagerly(cache: Cache) -> int:
    asyncio.get_running_loop().set_task_factory(asyncio.eager_task_factory)
    return await gather(cache)


async def task_group(cache: Cache, eager_start: bool = False) -> int:
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(fetch(cache, key), eager_start=eager_start) for key in KEYS]
    return sum([task.result() for task in tasks])


async def cache_first(cache: Cache) -> int:
    found = {key: cache[key] for key in KEYS if key in cache}
    missing = [key for key in KEYS if key not in found]
    found |= zip(missing, await asyncio.gather(*[load(key) for key in missing]), strict=True)
    return sum(found.values())


async def await_in_loop(cache: Cache) -> int:
    return sum([await fetch(cache, key) for key in KEYS])


def run(job: Callable[[Cache], Coroutine[Any, Any, int]], cache: Cache) -> int:
    return asyncio.run(job(cache))


def make_variants(wait: Callable[[int], bool]) -> dict[str, Callable[[], int]]:
    cache = {key: key for key in KEYS if not wait(key)}
    return {
        "gather()": partial(run, gather, cache),
        "gather(), eager_task_factory": partial(run, gather_eagerly, cache),
        "TaskGroup": partial(run, task_group, cache),
        "TaskGroup, eager_start=True": partial(run, partial(task_group, eager_start=True), cache),
        "cache first, tasks for the rest": partial(run, cache_first, cache),
    }


CASES = {
    "none has to wait": {
        **make_variants(lambda key: False),
        "await in a loop, no tasks": partial(run, await_in_loop, {key: key for key in KEYS}),
    },
    "5% have to wait": make_variants(lambda key: key % 20 == 0),
    "all have to wait": make_variants(lambda key: True),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

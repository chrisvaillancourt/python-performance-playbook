"""Run 1,000 coroutines that finish without waiting, and 1,000 that wait once."""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any

COUNT = 1000


async def cached(i: int) -> int:
    return i


async def waits(i: int) -> int:
    await asyncio.sleep(0)
    return i


type Job = Callable[[int], Coroutine[Any, Any, int]]


async def gather(job: Job) -> int:
    return sum(await asyncio.gather(*[job(i) for i in range(COUNT)]))


async def gather_eagerly(job: Job) -> int:
    asyncio.get_running_loop().set_task_factory(asyncio.eager_task_factory)
    return await gather(job)


async def task_group(job: Job, eager_start: bool = False) -> int:
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(job(i), eager_start=eager_start) for i in range(COUNT)]
    return sum([task.result() for task in tasks])


async def await_in_loop(job: Job) -> int:
    return sum([await job(i) for i in range(COUNT)])


def make_variants(job: Job) -> dict[str, Callable[[], int]]:
    return {
        "gather()": lambda: asyncio.run(gather(job)),
        "gather(), eager_task_factory": lambda: asyncio.run(gather_eagerly(job)),
        "TaskGroup": lambda: asyncio.run(task_group(job)),
        "TaskGroup, eager_start=True": lambda: asyncio.run(task_group(job, eager_start=True)),
    }


CASES = {
    "finish without waiting": {
        **make_variants(cached),
        "await in a loop, no tasks": lambda: asyncio.run(await_in_loop(cached)),
    },
    "wait once": make_variants(waits),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

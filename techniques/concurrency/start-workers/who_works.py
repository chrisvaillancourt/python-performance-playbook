"""Count how many of the four workers get one of four tiny tasks, in five pools of each kind.

uv run --no-project -p 3.15+gil who_works.py
"""

import multiprocessing
import os
import threading
from collections.abc import Callable
from concurrent.futures import (
    Executor,
    InterpreterPoolExecutor,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
from functools import partial

lazy import heavy

WORKERS = 4


def task(number: int) -> tuple[int, int]:
    assert heavy.VALUE is not None
    return os.getpid(), threading.get_native_id()


def main() -> None:
    pools: dict[str, Callable[[int], Executor]] = {
        method: partial(ProcessPoolExecutor, mp_context=multiprocessing.get_context(method))
        for method in ("fork", "forkserver", "spawn")
    }
    pools |= {"interpreters": InterpreterPoolExecutor, "threads": ThreadPoolExecutor}
    for name, make in pools.items():
        counts = []
        for _ in range(5):
            with make(WORKERS) as pool:
                counts.append(len(set(pool.map(task, range(WORKERS)))))
        print(f"{name}: {counts}")


if __name__ == "__main__":
    main()

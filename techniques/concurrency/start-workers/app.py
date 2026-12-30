"""Print how long four workers take to start, do one task each and stop.

    python app.py START IMPORT USE

START is a start method, `preload`, `interpreters` or `threads`. IMPORT says how this file imports
heavy.py: `top` or `lazy`. USE is 1 if the tasks need it.
"""

import multiprocessing
import sys
import time
from concurrent.futures import (
    Executor,
    InterpreterPoolExecutor,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)

WORKERS = 4
START, IMPORT, USE = sys.argv[1:]
if IMPORT == "top":
    import heavy
else:
    lazy import heavy


def task(number: int) -> int:
    return number * heavy.VALUE if USE == "1" else number


def make_pool() -> Executor:
    if START == "interpreters":
        return InterpreterPoolExecutor(WORKERS)
    if START == "threads":
        return ThreadPoolExecutor(WORKERS)
    context = multiprocessing.get_context("forkserver" if START == "preload" else START)
    if START == "preload":
        context.set_forkserver_preload(["__main__", "heavy"])
    return ProcessPoolExecutor(WORKERS, mp_context=context)


if __name__ == "__main__":
    for _ in range(2):  # The first pool, and one that is started later in the same program.
        start = time.perf_counter()
        with make_pool() as pool:
            assert list(pool.map(task, range(WORKERS))) == list(range(WORKERS))
        print(time.perf_counter() - start)

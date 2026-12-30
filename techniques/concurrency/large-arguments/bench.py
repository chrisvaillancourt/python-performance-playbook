"""Hand 16 MiB of bytes to one worker, which reads a single byte from them."""

import site
from concurrent.futures import (
    Executor,
    InterpreterPoolExecutor,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
from functools import cache, partial
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path

SIZE = 16 * 1024 * 1024
DATA = bytes(SIZE - 1) + b"\x07"


def last_byte(data: bytes | memoryview) -> int:
    return data[-1]


def last_shared_byte(name: str) -> int:
    memory = SharedMemory(name, track=False)
    try:
        assert memory.buf is not None
        return memory.buf[SIZE - 1]
    finally:
        memory.close()


@cache
def thread() -> Executor:
    return ThreadPoolExecutor(1)


@cache
def interpreter() -> Executor:
    # Lets the worker import this file when it isn't the main script, as in the tests.
    folder = str(Path(__file__).parent)
    return InterpreterPoolExecutor(1, initializer=partial(site.addsitedir, folder))


@cache
def process() -> Executor:
    return ProcessPoolExecutor(1)


def process_shared_memory() -> int:
    memory = SharedMemory(create=True, size=SIZE)
    try:
        assert memory.buf is not None
        memory.buf[:SIZE] = DATA
        return process().submit(last_shared_byte, memory.name).result()
    finally:
        memory.close()
        memory.unlink()


VARIANTS = {
    "process, bytes argument": lambda: process().submit(last_byte, DATA).result(),
    "process, SharedMemory": process_shared_memory,
    "interpreter, bytes argument": lambda: interpreter().submit(last_byte, DATA).result(),
    "interpreter, memoryview argument": lambda: (
        interpreter().submit(last_byte, memoryview(DATA)).result()
    ),
    "thread, bytes argument": lambda: thread().submit(last_byte, DATA).result(),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

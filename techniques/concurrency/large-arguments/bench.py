"""Hand bytes of three sizes to one worker, which reads a single byte, or all of them."""

import atexit
import random
import site
import zlib
from collections.abc import Callable
from concurrent.futures import (
    Executor,
    InterpreterPoolExecutor,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
)
from functools import cache, partial
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path

MIB = 1024 * 1024
LARGEST = 16 * MIB
type Data = bytes | memoryview
type Job = Callable[[Data], int]


def last_byte(data: Data) -> int:
    return data[-1]


def checksum(data: Data) -> int:
    return zlib.crc32(data)


def in_shared_memory(job: Job, name: str, size: int) -> int:
    memory = SharedMemory(name, track=False)
    try:
        assert memory.buf is not None
        with memory.buf[:size] as data:
            return job(data)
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


@cache
def lasting_segment() -> SharedMemory:
    memory = SharedMemory(create=True, size=LARGEST)
    atexit.register(memory.unlink)
    atexit.register(memory.close)
    return memory


def send(pool: Callable[[], Executor], job: Job, data: Data) -> int:
    return pool().submit(job, data).result()


def send_view(job: Job, data: bytes) -> int:
    return interpreter().submit(job, memoryview(data)).result()


def copy_and_send(memory: SharedMemory, job: Job, data: bytes) -> int:
    assert memory.buf is not None
    memory.buf[: len(data)] = data
    return process().submit(in_shared_memory, job, memory.name, len(data)).result()


def new_segment(job: Job, data: bytes) -> int:
    memory = SharedMemory(create=True, size=len(data))
    try:
        return copy_and_send(memory, job, data)
    finally:
        memory.close()
        memory.unlink()


def reused_segment(job: Job, data: bytes) -> int:
    return copy_and_send(lasting_segment(), job, data)


def read_one_byte(size: int) -> dict[str, Callable[[], int]]:
    data = random.Random(1).randbytes(size)
    return {
        "process, bytes": partial(send, process, last_byte, data),
        "process, new SharedMemory": partial(new_segment, last_byte, data),
        "process, SharedMemory used again": partial(reused_segment, last_byte, data),
        "interpreter, memoryview": partial(send_view, last_byte, data),
        "interpreter, bytes": partial(send, interpreter, last_byte, data),
    }


def read_everything(size: int) -> dict[str, Callable[[], int]]:
    data = random.Random(1).randbytes(size)
    return {
        "process, bytes": partial(send, process, checksum, data),
        "process, new SharedMemory": partial(new_segment, checksum, data),
        "interpreter, memoryview": partial(send_view, checksum, data),
        "thread, bytes": partial(send, thread, checksum, data),
    }


CASES = {
    "100 KB, the worker reads one byte": read_one_byte(100_000),
    "1 MiB, the worker reads one byte": read_one_byte(MIB),
    "16 MiB, the worker reads one byte": read_one_byte(LARGEST),
    "16 MiB, the worker reads it all": read_everything(LARGEST),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

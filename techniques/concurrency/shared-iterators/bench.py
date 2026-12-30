"""Let four threads take 20,000 values from one generator."""

import threading
from collections.abc import Callable, Generator, Iterator
from itertools import batched

COUNT = 20_000
THREADS = 4


def numbers() -> Generator[int]:
    yield from range(COUNT)


class LockedIterator:
    """What you would write before 3.15."""

    def __init__(self, source: Iterator[int]) -> None:
        self.source = source
        self.lock = threading.Lock()

    def __iter__(self) -> Iterator[int]:
        return self

    def __next__(self) -> int:
        with self.lock:
            return next(self.source)


def add_up(consume: Callable[[], int]) -> int:
    totals: list[int] = []
    threads = [threading.Thread(target=lambda: totals.append(consume())) for _ in range(THREADS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return sum(totals)


def with_lock_class() -> int:
    source = LockedIterator(numbers())
    return add_up(lambda: sum(source))


def with_serialize_iterator() -> int:
    source = threading.serialize_iterator(numbers())
    return add_up(lambda: sum(source))


def with_batches() -> int:
    source = threading.serialize_iterator(batched(numbers(), 200, strict=False))
    return add_up(lambda: sum(map(sum, source)))


VARIANTS = {
    "iterator class with a lock": with_lock_class,
    "threading.serialize_iterator": with_serialize_iterator,
    "serialize_iterator, batches of 200": with_batches,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

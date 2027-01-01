"""Let four threads share the items of one generator, with and without work on each item."""

import threading
from collections.abc import Callable, Generator, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from itertools import batched

THREADS = 4
type Work = Callable[[int], int]


def items(count: int) -> Generator[int]:
    yield from range(count)


def nothing(item: int) -> int:
    return item


def calculate(item: int) -> int:
    for step in range(300):
        item += step & 7
    return item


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


def handle(work: Work, source: Iterable[int]) -> int:
    return sum([work(item) for item in source])


def handle_batches(work: Work, source: Iterable[Iterable[int]]) -> int:
    return sum([handle(work, batch) for batch in source])


def in_threads(consume: Callable[[], int]) -> int:
    totals: list[int] = []
    threads = [threading.Thread(target=lambda: totals.append(consume())) for _ in range(THREADS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return sum(totals)


def one_thread(work: Work, count: int) -> int:
    return handle(work, items(count))


def lock_class(work: Work, count: int) -> int:
    return in_threads(partial(handle, work, LockedIterator(items(count))))


def serialized(work: Work, count: int) -> int:
    return in_threads(partial(handle, work, threading.serialize_iterator(items(count))))


def serialized_batches(size: int, work: Work, count: int) -> int:
    source = threading.serialize_iterator(batched(items(count), size, strict=False))
    return in_threads(partial(handle_batches, work, source))


def map_batches(size: int, work: Work, count: int) -> int:
    with ThreadPoolExecutor(THREADS) as pool:
        batches = batched(items(count), size, strict=False)
        return sum(pool.map(partial(handle, work), batches, buffersize=THREADS * 2))


def make_variants(work: Work, count: int, size: int) -> dict[str, Callable[[], int]]:
    return {
        "one thread, no lock": partial(one_thread, work, count),
        "iterator class with a lock": partial(lock_class, work, count),
        "serialize_iterator": partial(serialized, work, count),
        "serialize_iterator over batches": partial(serialized_batches, size, work, count),
        "executor.map over batches": partial(map_batches, size, work, count),
    }


CASES = {
    "20,000 items, no work, batches of 200": make_variants(nothing, 20_000, 200),
    "2,000 items, about 10 µs of work, batches of 20": make_variants(calculate, 2_000, 20),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

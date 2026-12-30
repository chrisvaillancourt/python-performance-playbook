"""Pass 10,000 items through a queue, between two threads and within one."""

import queue
import threading
from collections.abc import Callable

COUNT = 10_000
type AnyQueue = queue.Queue | queue.SimpleQueue


def between_threads(make_queue: Callable[[], AnyQueue]) -> int:
    items = make_queue()

    def produce() -> None:
        for i in range(COUNT):
            items.put(i)
        items.put(None)

    producer = threading.Thread(target=produce)
    producer.start()
    total = 0
    while (item := items.get()) is not None:
        total += item
    producer.join()
    return total


def within_one_thread(make_queue: Callable[[], AnyQueue]) -> int:
    items = make_queue()
    for i in range(COUNT):
        items.put(i)
    return sum([items.get() for _ in range(COUNT)])


CASES = {
    "two threads": {
        "queue.Queue": lambda: between_threads(queue.Queue),
        "queue.SimpleQueue": lambda: between_threads(queue.SimpleQueue),
    },
    "one thread": {
        "queue.Queue": lambda: within_one_thread(queue.Queue),
        "queue.SimpleQueue": lambda: within_one_thread(queue.SimpleQueue),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Pass 10,000 items through a queue, between two threads and within one."""

import queue
import threading
from collections.abc import Callable
from itertools import batched

COUNT = 10_000
type AnyQueue = queue.Queue | queue.SimpleQueue


def between_threads(make_queue: Callable[[], AnyQueue]) -> int:
    """The producer never stops, so the consumer rarely finds the queue empty."""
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


def lists_between_threads(make_queue: Callable[[], AnyQueue]) -> int:
    batches = make_queue()

    def produce() -> None:
        for batch in batched(range(COUNT), 100, strict=False):
            batches.put(batch)
        batches.put(None)

    producer = threading.Thread(target=produce)
    producer.start()
    total = 0
    while (batch := batches.get()) is not None:
        for item in batch:
            total += item
    producer.join()
    return total


def one_at_a_time(make_queue: Callable[[], AnyQueue]) -> int:
    """Each thread waits for the other before it goes on, so every `get` has to wait."""
    questions, answers = make_queue(), make_queue()

    def answer() -> None:
        while (item := questions.get()) is not None:
            answers.put(item)

    other = threading.Thread(target=answer)
    other.start()
    total = 0
    for i in range(COUNT // 10):
        questions.put(i)
        total += answers.get()
    questions.put(None)
    other.join()
    return total


def within_one_thread(make_queue: Callable[[], AnyQueue]) -> int:
    items = make_queue()
    for i in range(COUNT):
        items.put(i)
    return sum([items.get() for _ in range(COUNT)])


CASES = {
    "two threads, 10,000 items": {
        "queue.Queue": lambda: between_threads(queue.Queue),
        "queue.SimpleQueue": lambda: between_threads(queue.SimpleQueue),
        "queue.Queue, 100 items in each put": lambda: lists_between_threads(queue.Queue),
    },
    "two threads, 1,000 questions and answers": {
        "queue.Queue": lambda: one_at_a_time(queue.Queue),
        "queue.SimpleQueue": lambda: one_at_a_time(queue.SimpleQueue),
    },
    "one thread, 10,000 items": {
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

"""Do 100,000 steps in one thread, or in four that share state or keep their own."""

import threading
from collections.abc import Callable

STEPS = 100_000
THREADS = 4


def run_threads(target: Callable[..., None], arguments: list[tuple]) -> None:
    threads = [threading.Thread(target=target, args=args) for args in arguments]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


class Counter:
    def __init__(self) -> None:
        self.value = 0
        self.lock = threading.Lock()


def count_every_step(counter: Counter, steps: int) -> None:
    for _ in range(steps):
        with counter.lock:
            counter.value += 1


def count_locally(counter: Counter, steps: int) -> None:
    value = 0
    for _ in range(steps):
        value += 1
    with counter.lock:
        counter.value += value


def count(target: Callable[..., None], threads: int) -> int:
    counter = Counter()
    run_threads(target, [(counter, STEPS // threads)] * threads)
    return counter.value


class Setting:
    def __init__(self) -> None:
        self.value = object()


def make_settings() -> list[Setting]:
    return [Setting() for _ in range(10)]


def read_settings(settings: list[Setting], steps: int) -> None:
    for _ in range(steps // len(settings)):
        for setting in settings:
            setting.value  # noqa: B018


SHARED = make_settings()
OWN = [make_settings() for _ in range(THREADS)]


def read(copies: list[list[Setting]]) -> int:
    run_threads(read_settings, [(settings, STEPS // len(copies)) for settings in copies])
    return STEPS


def append_steps(results: list[int], steps: int) -> None:
    for i in range(steps):
        results.append(i)


def append(lists: list[list[int]]) -> int:
    run_threads(append_steps, [(results, STEPS // len(lists)) for results in lists])
    return STEPS


CASES = {
    "count steps": {
        "1 thread, lock for each step": lambda: count(count_every_step, 1),
        "4 threads, lock for each step": lambda: count(count_every_step, THREADS),
        "4 threads, count locally and add once": lambda: count(count_locally, THREADS),
    },
    "read 10 objects": {
        "1 thread": lambda: read([SHARED]),
        "4 threads, the same objects": lambda: read([SHARED] * THREADS),
        "4 threads, a copy for each": lambda: read(OWN),
    },
    "append results": {
        "1 thread": lambda: append([[]]),
        "4 threads, one list": lambda: append([[]] * THREADS),
        "4 threads, a list for each": lambda: append([[] for _ in range(THREADS)]),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

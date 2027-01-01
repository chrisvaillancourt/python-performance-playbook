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


def make_and_read_settings(steps: int) -> None:
    read_settings(make_settings(), steps)


# Made by the main thread, so the threads read objects that another thread has made.
SHARED = make_settings()
COPIES = [make_settings() for _ in range(THREADS)]


def read(copies: list[list[Setting]]) -> int:
    run_threads(read_settings, [(settings, STEPS // len(copies)) for settings in copies])
    return STEPS


def read_own(threads: int) -> int:
    run_threads(make_and_read_settings, [(STEPS // threads,)] * threads)
    return STEPS


def append_steps(results: list[int], steps: int) -> None:
    for i in range(steps):
        results.append(i)


def append_to_one_list() -> int:
    results: list[int] = []
    run_threads(append_steps, [(results, STEPS // THREADS)] * THREADS)
    return len(results)


def append_to_own_list(parts: list[list[int]], steps: int) -> None:
    results: list[int] = []
    append_steps(results, steps)
    parts.append(results)


def append_to_own_lists(threads: int) -> int:
    parts: list[list[int]] = []
    run_threads(append_to_own_list, [(parts, STEPS // threads)] * threads)
    return sum(map(len, parts))


CASES = {
    "count steps": {
        "1 thread, lock for each step": lambda: count(count_every_step, 1),
        "1 thread, count locally and add once": lambda: count(count_locally, 1),
        "4 threads, lock for each step": lambda: count(count_every_step, THREADS),
        "4 threads, count locally and add once": lambda: count(count_locally, THREADS),
    },
    "read 10 objects": {
        "1 thread, objects it made": lambda: read_own(1),
        "1 thread, objects made by another": lambda: read([SHARED]),
        "4 threads, the same objects": lambda: read([SHARED] * THREADS),
        "4 threads, copies made by another": lambda: read(COPIES),
        "4 threads, each makes its copy": lambda: read_own(THREADS),
    },
    "append results": {
        "1 thread": lambda: append_to_own_lists(1),
        "4 threads, one list": append_to_one_list,
        "4 threads, a list for each": lambda: append_to_own_lists(THREADS),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

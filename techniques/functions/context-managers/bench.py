"""Enter and leave a trivial context 1,000 times."""

from collections.abc import Generator
from contextlib import contextmanager


class Counter:
    active = 0


@contextmanager
def generator_manager() -> Generator[None]:
    Counter.active += 1
    try:
        yield
    finally:
        Counter.active -= 1


class ClassManager:
    def __enter__(self) -> None:
        Counter.active += 1

    def __exit__(self, *error: object) -> None:
        Counter.active -= 1


def use_generator() -> int:
    for _ in range(1000):
        with generator_manager():
            pass
    return Counter.active


def use_class() -> int:
    for _ in range(1000):
        with ClassManager():
            pass
    return Counter.active


ONE_INSTANCE = ClassManager()


def use_one_instance() -> int:
    for _ in range(1000):
        with ONE_INSTANCE:
            pass
    return Counter.active


def use_try() -> int:
    for _ in range(1000):
        Counter.active += 1
        try:
            pass
        finally:
            Counter.active -= 1
    return Counter.active


VARIANTS = {
    "@contextmanager": use_generator,
    "class with __enter__": use_class,
    "one instance of the class": use_one_instance,
    "try / finally": use_try,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

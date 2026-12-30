"""Call a small function 1,000 times: in line, and with different ways to pass arguments."""

from collections.abc import Callable
from functools import partial
from typing import Any

ITEMS = range(1000)


def clamp(value: int, low: int = 0, high: int = 500) -> int:
    return low if value < low else high if value > high else value


def call_in_loop() -> int:
    total = 0
    for item in ITEMS:
        total += clamp(item, 0, 500)
    return total


def inline() -> int:
    total = 0
    for item in ITEMS:
        total += 0 if item < 0 else 500 if item > 500 else item
    return total


def forward(*args: Any, **kwargs: Any) -> int:
    return clamp(*args, **kwargs)


def positional() -> int:
    return [clamp(item, 0, 500) for item in ITEMS][-1]


def keywords() -> int:
    return [clamp(item, low=0, high=500) for item in ITEMS][-1]


def through_forwarder() -> int:
    return [forward(item, low=0, high=500) for item in ITEMS][-1]


def through(func: Callable[[int], int]) -> Callable[[], int]:
    def call() -> int:
        return [func(item) for item in ITEMS][-1]

    return call


CASES = {
    "add 1,000 clamped values": {"call a function": call_in_loop, "same code in the loop": inline},
    "1,000 calls": {
        "positional": positional,
        "keywords": keywords,
        "lambda": through(lambda item: clamp(item, 0, 500)),
        "functools.partial": through(partial(clamp, low=0, high=500)),
        "wrapper with *args, **kwargs": through_forwarder,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

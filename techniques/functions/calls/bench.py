"""Call a small function 1,000 times: in line, and with different ways to pass arguments."""

from collections.abc import Callable, Iterable
from functools import Placeholder, partial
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


def clamp_all(values: Iterable[int], low: int = 0, high: int = 500) -> list[int]:
    return [low if v < low else high if v > high else v for v in values]


def batch() -> int:
    return sum(clamp_all(ITEMS, 0, 500))


def forward(*args: Any, **kwargs: Any) -> int:
    return clamp(*args, **kwargs)


def positional() -> int:
    return [clamp(item, 0, 500) for item in ITEMS][-1]


def keywords() -> int:
    return [clamp(item, low=0, high=500) for item in ITEMS][-1]


def forward_positional() -> int:
    return [forward(item, 0, 500) for item in ITEMS][-1]


def forward_keywords() -> int:
    return [forward(item, low=0, high=500) for item in ITEMS][-1]


def through(func: Callable[[int], int]) -> Callable[[], int]:
    def call() -> int:
        return [func(item) for item in ITEMS][-1]

    return call


GAP: Any = Placeholder  # Type checkers don't know that it may stand for any argument.
WITH_GAP: Any = partial(clamp, GAP, 0, 500)
CASES = {
    "add 1,000 clamped values": {
        "call a function": call_in_loop,
        "same code in the loop": inline,
        "pass the whole batch to a function": batch,
    },
    "1,000 calls": {
        "positional": positional,
        "keywords": keywords,
        "lambda": through(lambda item: clamp(item, 0, 500)),
        "partial(clamp, Placeholder, 0, 500)": through(WITH_GAP),
        "partial(clamp, low=0, high=500)": through(partial(clamp, low=0, high=500)),
        "wrapper with *args, **kwargs, positional": forward_positional,
        "wrapper with *args, **kwargs, keywords": forward_keywords,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""The same small workloads on 3.14 and on each 3.15 build."""

import re
from collections import Counter

BUILDS = ["py314", "gil", "jit", "ft"]
WORDS = [f"word{i % 97}" for i in range(2000)]
LINES = [f"2026-12-30 level=info status={200 + i % 5} path=/items/{i}" for i in range(300)]
STATUS = re.compile(r"status=(\d+)")


class Point:
    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y

    def squared(self) -> float:
        return self.x * self.x + self.y * self.y


POINTS = [Point(i, i + 0.5) for i in range(1000)]


def float_loop() -> float:
    x = 0.0
    for i in range(2000):
        x = x * 0.5 + i * 1.5 - 0.25
    return x


def integer_loop() -> int:
    x = 0
    for i in range(2000):
        x = (x * 31 + i) & 0xFFFF
    return x


def attributes() -> float:
    total = 0.0
    for point in POINTS:
        total += point.x * point.y
    return total


def method_calls() -> float:
    total = 0.0
    for point in POINTS:
        total += point.squared()
    return total


def create_objects() -> int:
    return len([Point(i, i) for i in range(1000)])


def generator() -> int:
    return sum(i * i for i in range(2000))


def fibonacci(n: int = 16) -> int:
    return n if n < 2 else fibonacci(n - 1) + fibonacci(n - 2)


def count_words() -> int:
    counts: dict[str, int] = {}
    for word in WORDS:
        counts[word] = counts.get(word, 0) + 1
    return len(counts)


def c_heavy() -> int:
    return len(Counter(match[1] for line in LINES if (match := STATUS.search(line))))


VARIANTS = {
    "float arithmetic": float_loop,
    "integer arithmetic": integer_loop,
    "attribute reads": attributes,
    "method calls": method_calls,
    "object creation": create_objects,
    "generator expression": generator,
    "recursion": fibonacci,
    "dict updates": count_words,
    "regex and Counter": c_heavy,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

"""Use a function from math or a method of int in place of the same steps in Python."""

import math
import operator
import random
from collections.abc import Callable

random_source = random.Random(1)
XS = [random_source.randrange(1000) * 0.5 for _ in range(1000)]
YS = [random_source.randrange(1000) * 0.5 for _ in range(1000)]
QUANTITIES = [random_source.randrange(1000) for _ in range(1000)]
NUMBERS = random_source.choices(range(2**32), k=100)
BASES = random_source.choices(range(2, 100_000), k=100)
PRIME = 2**61 - 1
Coordinates = tuple[float, float, float]


def dot_loop(xs: list[float], ys: list[float] | list[int]) -> float:
    total = 0.0
    for x, y in zip(xs, ys, strict=True):
        total += x * y
    return total


def bits_string() -> int:
    return sum([bin(x).count("1") for x in NUMBERS])


def bits_method() -> int:
    return sum([x.bit_count() for x in NUMBERS])


def square_then_modulo() -> int:
    return sum([a * a % PRIME for a in BASES])


def square_with_pow() -> int:
    return sum([pow(a, 2, PRIME) for a in BASES])


def power_then_modulo(exponent: int) -> Callable[[], int]:
    return lambda: 12_345**exponent % PRIME


def power_with_modulo(exponent: int) -> Callable[[], int]:
    return lambda: pow(12_345, exponent, PRIME)


class Point:
    def __init__(self, x: float, y: float, z: float) -> None:
        self.x = x
        self.y = y
        self.z = z


def make_point() -> Coordinates:
    return random_source.random(), random_source.random(), random_source.random()


TUPLES = [(make_point(), make_point()) for _ in range(100)]
POINTS = [(Point(*a), Point(*b)) for a, b in TUPLES]


def tuples_by_hand() -> float:
    total = 0.0
    for (x1, y1, z1), (x2, y2, z2) in TUPLES:
        dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
        total += math.sqrt(dx * dx + dy * dy + dz * dz)
    return round(total, 6)


def tuples_dist() -> float:
    total = 0.0
    for a, b in TUPLES:
        total += math.dist(a, b)
    return round(total, 6)


def objects_by_hand() -> float:
    total = 0.0
    for a, b in POINTS:
        dx, dy, dz = b.x - a.x, b.y - a.y, b.z - a.z
        total += math.sqrt(dx * dx + dy * dy + dz * dz)
    return round(total, 6)


def objects_dist() -> float:
    total = 0.0
    for a, b in POINTS:
        total += math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))
    return round(total, 6)


CASES = {
    "dot product of 1,000 floats": {
        "loop": lambda: dot_loop(XS, YS),
        "sum(map(operator.mul, xs, ys))": lambda: sum(map(operator.mul, XS, YS, strict=True)),
        "math.sumprod(xs, ys)": lambda: math.sumprod(XS, YS),
    },
    "1,000 prices (float) × quantities (int)": {
        "loop": lambda: dot_loop(XS, QUANTITIES),
        "math.sumprod(xs, ys)": lambda: math.sumprod(XS, QUANTITIES),
    },
    "count set bits": {'bin(x).count("1")': bits_string, "x.bit_count()": bits_method},
    "square with a modulus": {"a * a % m": square_then_modulo, "pow(a, 2, m)": square_with_pow},
    "power with a modulus, exponent 50": {
        "a**b % m": power_then_modulo(50),
        "pow(a, b, m)": power_with_modulo(50),
    },
    "power with a modulus, exponent 6,789": {
        "a**b % m": power_then_modulo(6789),
        "pow(a, b, m)": power_with_modulo(6789),
    },
    "distance in 3D, points are tuples": {
        "math.sqrt(dx * dx + dy * dy + dz * dz)": tuples_by_hand,
        "math.dist(a, b)": tuples_dist,
    },
    "distance in 3D, points are objects": {
        "math.sqrt(dx * dx + dy * dy + dz * dz)": objects_by_hand,
        "math.dist((a.x, a.y, a.z), ...)": objects_dist,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

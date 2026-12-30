"""Use a function from math or a method of int in place of the same steps in Python."""

import math
import random

random_source = random.Random(1)
XS = [random_source.randrange(1000) * 0.5 for _ in range(1000)]
YS = [random_source.randrange(1000) * 0.5 for _ in range(1000)]
NUMBERS = random_source.choices(range(2**32), k=100)
PRIME = 2**61 - 1


def dot_loop() -> float:
    total = 0.0
    for x, y in zip(XS, YS, strict=True):
        total += x * y
    return total


def dot_generator() -> float:
    return sum(x * y for x, y in zip(XS, YS, strict=True))


def dot_sumprod() -> float:
    return math.sumprod(XS, YS)


def bits_string() -> int:
    return sum([bin(x).count("1") for x in NUMBERS])


def bits_method() -> int:
    return sum([x.bit_count() for x in NUMBERS])


def power_then_modulo() -> int:
    return 12_345**6789 % PRIME


def power_modulo() -> int:
    return pow(12_345, 6789, PRIME)


def distance_by_hand() -> int:
    (x1, y1, z1), (x2, y2, z2) = (0.0, 3.0, 6.0), (2.0, 6.0, 0.0)
    for _ in range(100):
        distance = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2 + (z2 - z1) ** 2)
    return round(distance)


def distance_math() -> int:
    a, b = (0.0, 3.0, 6.0), (2.0, 6.0, 0.0)
    for _ in range(100):
        distance = math.dist(a, b)
    return round(distance)


CASES = {
    "dot product of 1,000 floats": {
        "loop": dot_loop,
        "sum(x * y for ...)": dot_generator,
        "math.sumprod(xs, ys)": dot_sumprod,
    },
    "count set bits": {'bin(x).count("1")': bits_string, "x.bit_count()": bits_method},
    "modular power": {"a**b % m": power_then_modulo, "pow(a, b, m)": power_modulo},
    "distance in 3D": {"math.sqrt() by hand": distance_by_hand, "math.dist(a, b)": distance_math},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

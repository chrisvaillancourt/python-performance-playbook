# /// script
# dependencies = [
#     "cffi>=2.1",
#     "cython>=3.3",
#     "mypy[mypyc]>=2.5",
#     "numpy>=2.0",
#     "rapidfuzz>=4.0",
#     "setuptools>=84",
# ]
# ///
"""Three functions in plain Python and compiled: two loops, and one call that does next to nothing.

build.py compiles them on first use, which needs a C compiler. The loops get other words or prices
in each call, because the processor learns the branches of data that comes again and again.
"""

import ctypes
import random
import sys
import time
from array import array
from collections.abc import Callable
from functools import cache
from itertools import cycle
from pathlib import Path
from typing import Any

import numpy as np
from rapidfuzz.distance import Levenshtein

sys.path.insert(0, str(Path(__file__).parent))  # The runner loads this file by its path.
import kernels  # noqa: E402  # ty: ignore[import-not-found]
from build import build, load  # noqa: E402  # ty: ignore[import-not-found]

try:
    import numba  # ty: ignore[import-not-found]
except ImportError:
    numba = None

GIL_ONLY = ["numba>=0.68"]
GIL_RETURNS = True  # "Cython, unchanged" doesn't declare that it supports free threading.
random_source = random.Random(1)
LETTERS = "abcdefghij"


def make_word() -> str:
    return "".join(random_source.choices(LETTERS, k=150))


def make_prices() -> list[float]:
    prices = [100.0]
    for _ in range(9_999):
        prices.append(prices[-1] * random_source.uniform(0.99, 1.0101))
    return prices


PAIRS = [(make_word(), make_word()) for _ in range(20)]
PRICES = [make_prices() for _ in range(20)]
PRICE_ARRAYS = [array("d", prices) for prices in PRICES]
NUMPY_PRICES = [np.array(prices) for prices in PRICES]
VALUES = [i * 7 % 100 for i in range(1000)]

compiled = cache(load)  # Compiles and imports on first use, so a test can skip what it can't build.


def edit_distance_tuned(a: str, b: str) -> int:
    """Plain Python that keeps one row and avoids `min` and indexing, both hidden costs."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        diagonal = row[0]
        row[0] = left = i
        for j, y in enumerate(b, 1):
            above = row[j]
            if x != y:
                if above < diagonal:
                    diagonal = above
                if left < diagonal:
                    diagonal = left
                diagonal += 1
            row[j] = left = diagonal
            diagonal = above
    return row[-1]


def largest_drop_numpy(prices: np.ndarray) -> float:
    return float((np.maximum.accumulate(prices) - prices).max())


@cache
def library() -> ctypes.CDLL:
    library = ctypes.CDLL(str(build("library.so")))
    library.clamp.argtypes = [ctypes.c_long] * 3
    library.clamp.restype = ctypes.c_long
    return library


def edit_distance_cffi(a: str, b: str) -> int:
    return compiled("with_cffi").lib.edit_distance(a, len(a), b, len(b))


def call_each(clamp: Callable[[int, int, int], int]) -> int:
    total = 0
    for value in VALUES:
        total += clamp(value, 10, 90)
    return total


@cache
def with_numba() -> dict[str, Any]:
    """Compile with Numba. It has no fast path for str, so the text goes in as arrays."""
    assert numba is not None

    def distance(a, b):
        row = np.arange(len(b) + 1)
        for i in range(len(a)):
            diagonal = row[0]
            row[0] = i + 1
            for j in range(len(b)):
                above = row[j + 1]
                row[j + 1] = min(diagonal + (a[i] != b[j]), above + 1, row[j] + 1)
                diagonal = above
        return row[-1]

    functions = [distance, kernels.largest_drop]
    return {function.__name__: numba.njit(function) for function in functions}


def edit_distance_numba(a: str, b: str) -> int:
    texts = [np.frombuffer(text.encode("utf-32-le"), dtype=np.uint32) for text in (a, b)]
    return int(with_numba()["distance"](*texts))


def on_pairs(function: Callable[[str, str], int]) -> Callable[[], float]:
    turns = cycle(PAIRS)
    return lambda: function(*next(turns))


def on_prices(function: Callable[[Any], float], inputs: list[Any]) -> Callable[[], float]:
    turns = cycle(inputs)
    return lambda: function(next(turns))


CASES: dict[str, dict[str, Callable[[], float]]] = {
    "edit distance, two 150-letter words": {
        "plain Python": on_pairs(kernels.edit_distance),
        "plain Python, tuned": on_pairs(edit_distance_tuned),
        "rapidfuzz, a package": on_pairs(Levenshtein.distance),
        "mypyc, typed": on_pairs(lambda a, b: compiled("mypyc_typed").edit_distance(a, b)),
        "Cython, unchanged": on_pairs(
            lambda a, b: compiled("cython_unchanged").edit_distance(a, b)
        ),
        "Cython, typed": on_pairs(lambda a, b: compiled("cython_typed").edit_distance(a, b)),
        "Numba": on_pairs(edit_distance_numba),
        "C with cffi": on_pairs(edit_distance_cffi),
    },
    "largest drop in 10,000 prices": {
        "plain Python": on_prices(kernels.largest_drop, PRICES),
        "mypyc, unchanged": on_prices(
            lambda prices: compiled("mypyc_unchanged").largest_drop(prices), PRICES
        ),
        "Cython, typed": on_prices(
            lambda prices: compiled("cython_typed").largest_drop(prices), PRICE_ARRAYS
        ),
        "Cython, typed, from a list": on_prices(
            lambda prices: compiled("cython_typed").largest_drop(array("d", prices)), PRICES
        ),
        "NumPy": on_prices(largest_drop_numpy, NUMPY_PRICES),
        "Numba": on_prices(lambda prices: with_numba()["largest_drop"](prices), NUMPY_PRICES),
    },
    "1,000 calls of a tiny function": {
        "plain Python": lambda: call_each(kernels.clamp),
        "C with cffi": lambda: call_each(compiled("with_cffi").lib.clamp),
        "C with ctypes": lambda: call_each(library().clamp),
    },
}
if numba is None:
    for variants in CASES.values():
        variants.pop("Numba", None)

if __name__ == "__main__":
    import pyperf

    def timer(func: Callable[[], float]) -> Callable[[int], float]:
        once = cache(func)

        def measure(loops: int) -> float:
            once()  # Building, importing and Numba's compilation don't count.
            start = time.perf_counter()
            for _ in range(loops):
                func()
            return time.perf_counter() - start

        return measure

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            metadata = {"case": case, "variant": name}
            runner.bench_time_func(f"{case}: {name}", timer(func), metadata=metadata)

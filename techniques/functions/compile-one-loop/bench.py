# /// script
# dependencies = ["cffi>=2.1", "cython>=3.3", "mypy[mypyc]>=2.5", "numpy>=2.0", "setuptools>=84"]
# ///
"""Three functions in plain Python and compiled: two loops, and one call that does next to nothing.

build.py compiles them on first use, which needs a C compiler.
"""

import ctypes
import random
import sys
import time
from array import array
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np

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
A = "".join(random_source.choices(LETTERS, k=150))
B = "".join(random_source.choices(LETTERS, k=150))
PRICES = [100.0]
for _ in range(9_999):
    PRICES.append(PRICES[-1] * random_source.uniform(0.99, 1.0101))
PRICE_ARRAY = array("d", PRICES)
NUMPY_PRICES = np.array(PRICES)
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
    text = [ctypes.c_wchar_p, ctypes.c_size_t]
    library.edit_distance.argtypes = [*text, *text]
    library.largest_drop.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    library.largest_drop.restype = ctypes.c_double
    library.clamp.argtypes = [ctypes.c_long] * 3
    library.clamp.restype = ctypes.c_long
    return library


def edit_distance_cffi(a: str, b: str) -> int:
    return compiled("with_cffi").lib.edit_distance(a, len(a), b, len(b))


def edit_distance_ctypes(a: str, b: str) -> int:
    return library().edit_distance(a, len(a), b, len(b))


def largest_drop_cffi(prices: array) -> float:
    module = compiled("with_cffi")
    return module.lib.largest_drop(module.ffi.from_buffer("double[]", prices), len(prices))


def largest_drop_ctypes(prices: array) -> float:
    address, count = prices.buffer_info()
    return library().largest_drop(address, count)


def call_each(clamp: Callable[[int, int, int], int]) -> int:
    total = 0
    for value in VALUES:
        total += clamp(value, 10, 90)
    return total


def clamp_inline() -> int:
    total = 0
    for value in VALUES:
        total += 10 if value < 10 else 90 if value > 90 else value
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

    functions = [distance, kernels.largest_drop, kernels.clamp]
    return {function.__name__: numba.njit(function) for function in functions}


def edit_distance_numba(a: str, b: str) -> int:
    texts = [np.frombuffer(text.encode("utf-32-le"), dtype=np.uint32) for text in (a, b)]
    return int(with_numba()["distance"](*texts))


CASES: dict[str, dict[str, Callable[[], float]]] = {
    "edit distance, two 150-letter words": {
        "plain Python": lambda: kernels.edit_distance(A, B),
        "plain Python, tuned": lambda: edit_distance_tuned(A, B),
        "mypyc, unchanged": lambda: compiled("mypyc_unchanged").edit_distance(A, B),
        "mypyc, typed": lambda: compiled("mypyc_typed").edit_distance(A, B),
        "Cython, unchanged": lambda: compiled("cython_unchanged").edit_distance(A, B),
        "Cython, typed": lambda: compiled("cython_typed").edit_distance(A, B),
        "Numba": lambda: edit_distance_numba(A, B),
        "C with cffi": lambda: edit_distance_cffi(A, B),
        "C with ctypes": lambda: edit_distance_ctypes(A, B),
    },
    "largest drop in 10,000 prices": {
        "plain Python": lambda: kernels.largest_drop(PRICES),
        "mypyc, unchanged": lambda: compiled("mypyc_unchanged").largest_drop(PRICES),
        "Cython, unchanged": lambda: compiled("cython_unchanged").largest_drop(PRICES),
        "Cython, typed": lambda: compiled("cython_typed").largest_drop(PRICE_ARRAY),
        "Cython, typed, from a list": lambda: compiled("cython_typed").largest_drop(
            array("d", PRICES)
        ),
        "NumPy": lambda: largest_drop_numpy(NUMPY_PRICES),
        "NumPy, from a list": lambda: largest_drop_numpy(np.array(PRICES)),
        "Numba": lambda: with_numba()["largest_drop"](NUMPY_PRICES),
        "C with cffi": lambda: largest_drop_cffi(PRICE_ARRAY),
        "C with ctypes": lambda: largest_drop_ctypes(PRICE_ARRAY),
    },
    "1,000 calls of a tiny function": {
        "plain Python": lambda: call_each(kernels.clamp),
        "plain Python, written inline": clamp_inline,
        "mypyc, unchanged": lambda: call_each(compiled("mypyc_unchanged").clamp),
        "Cython, typed": lambda: call_each(compiled("cython_typed").clamp),
        "Numba": lambda: call_each(with_numba()["clamp"]),
        "C with cffi": lambda: call_each(compiled("with_cffi").lib.clamp),
        "C with ctypes": lambda: call_each(library().clamp),
    },
}
if numba is None:
    for variants in CASES.values():
        del variants["Numba"]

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

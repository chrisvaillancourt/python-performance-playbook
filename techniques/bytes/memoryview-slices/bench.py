"""Cut a buffer into 100 pieces of different sizes, and hand each one on."""

from collections.abc import Callable
from functools import partial

DATA = bytes(100 * 64 * 1024)


def slice_bytes(size: int) -> int:
    total = 0
    data = DATA
    for start in range(0, size * 100, size):
        total += len(data[start : start + size])
    return total


def slice_view(size: int) -> int:
    total = 0
    data = memoryview(DATA)
    for start in range(0, size * 100, size):
        total += len(data[start : start + size])
    return total


def make_variants(size: int) -> dict[str, Callable[[], int]]:
    return {
        "bytes": partial(slice_bytes, size),
        "memoryview": partial(slice_view, size),
    }


CASES = {
    "16 B pieces": make_variants(16),
    "4 KiB pieces": make_variants(4096),
    "64 KiB pieces": make_variants(65536),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

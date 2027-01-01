"""Cut a buffer into 100 pieces, alone and together with the work that follows."""

import hashlib
import random
import tempfile
from collections.abc import Buffer, Callable
from functools import partial

DATA = random.Random(1).randbytes(100 * 64 * 1024)
FILE = tempfile.TemporaryFile(buffering=0)


def slice_bytes(work: Callable[[Buffer], int], size: int) -> int:
    total = 0
    data = DATA
    for start in range(0, size * 100, size):
        total += work(data[start : start + size])
    return total


def slice_view(work: Callable[[Buffer], int], size: int) -> int:
    total = 0
    data = memoryview(DATA)
    for start in range(0, size * 100, size):
        total += work(data[start : start + size])
    return total


def shorten(data: bytes | memoryview) -> int:
    """Take 64 KiB at a time from the front, as a loop around `send` does."""
    rounds = 0
    while data:
        data = data[65536:]
        rounds += 1
    return rounds


def hash_piece(piece: Buffer) -> int:
    return hashlib.sha256(piece).digest()[0]


def write_piece(piece: Buffer) -> int:
    FILE.seek(0)
    return FILE.write(piece)


def make_variants(work: Callable, size: int) -> dict[str, Callable[[], int]]:
    return {
        "bytes": partial(slice_bytes, work, size),
        "memoryview": partial(slice_view, work, size),
    }


CASES = {
    "cut 16 B pieces": make_variants(len, 16),
    "cut 4 KiB pieces": make_variants(len, 4096),
    "cut 64 KiB pieces": make_variants(len, 65536),
    "cut and hash 4 KiB pieces": make_variants(hash_piece, 4096),
    "cut and hash 64 KiB pieces": make_variants(hash_piece, 65536),
    "cut and write 64 KiB pieces": make_variants(write_piece, 65536),
    "shorten 6.25 MiB by 64 KiB at a time": {
        "bytes": lambda: shorten(DATA),
        "memoryview": lambda: shorten(memoryview(DATA)),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

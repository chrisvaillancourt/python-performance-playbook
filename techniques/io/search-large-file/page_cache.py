"""Check that bench.py really drops the file from the page cache. Linux only.

uv run --no-project -p 3.15+gil page_cache.py
"""

import ctypes
import os
import time

import bench

PAGE = 4096


def cached_share() -> float:
    """Ask the kernel which pages of the file are in memory. Mapping it doesn't load any."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.mmap.restype = ctypes.c_void_p
    libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, *[ctypes.c_int] * 3, ctypes.c_long]
    size = bench.PATH.stat().st_size
    file = os.open(bench.PATH, os.O_RDONLY)
    address = ctypes.c_void_p(libc.mmap(None, size, 1, 1, file, 0))  # PROT_READ, MAP_SHARED
    pages = (ctypes.c_ubyte * ((size + PAGE - 1) // PAGE))()
    assert libc.mincore(address, ctypes.c_size_t(size), pages) == 0
    libc.munmap(address, ctypes.c_size_t(size))
    os.close(file)
    return sum([page & 1 for page in pages]) / len(pages)


if __name__ == "__main__":
    bench.make_file()
    bench.PATH.read_bytes()
    print(f"after reading the file: {cached_share():.0%} in memory")
    bench.forget_file()
    print(f"after forget_file(): {cached_share():.0%} in memory")
    start = time.perf_counter()
    size = len(bench.PATH.read_bytes())
    print(f"reading it again: {size / 1e9 / (time.perf_counter() - start):.1f} GB/s")

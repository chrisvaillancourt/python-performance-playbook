"""Compress and decompress 390 kB of log lines with gzip and Zstandard."""

import gzip
import random
from collections.abc import Callable
from compression import zstd
from functools import partial

random_source = random.Random(1)


def line(second: int) -> str:
    request = random_source.getrandbits(32)
    item = random_source.randrange(5000)
    clock = f"{second // 60 % 60:02}:{second % 60:02}"
    return (
        f"2026-12-30T12:{clock}Z INFO request id={request:08x} path=/api/items/{item} status=200\n"
    )


DATA = "".join([line(second) for second in range(5000)]).encode()


def compressor(compress: Callable[[bytes], bytes]) -> tuple[str, Callable[[], bool]]:
    size = len(compress(DATA)) / len(DATA)
    return f"{size:.1%} of the size", lambda: len(compress(DATA)) < len(DATA)


def make_variants() -> dict[str, Callable[[], bool]]:
    variants = {}
    for level in (1, 6):
        size, run = compressor(partial(gzip.compress, compresslevel=level))
        variants[f"gzip level {level}: {size}"] = run
    for level in (1, 3, 19):
        size, run = compressor(partial(zstd.compress, level=level))
        variants[f"zstd level {level}: {size}"] = run
    return variants


GZIP = gzip.compress(DATA)
ZSTD = zstd.compress(DATA)
CASES = {
    "compress": make_variants(),
    "decompress": {
        "gzip.decompress": lambda: gzip.decompress(GZIP),
        "zstd.decompress": lambda: zstd.decompress(ZSTD),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

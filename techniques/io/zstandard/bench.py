# /// script
# dependencies = ["isal>=1.9.1"]
# ///
"""Compress 390 kB of log lines and 365 kB of Python source code, and decompress the lines."""

import gzip
import inspect
import random
import subprocess
import tarfile
import typing
from collections.abc import Callable
from compression import zstd
from functools import partial

from isal import igzip

random_source = random.Random(1)


def line(second: int) -> str:
    request = random_source.getrandbits(32)
    item = random_source.randrange(5000)
    clock = f"{second // 60 % 60:02}:{second % 60:02}"
    return (
        f"2026-12-30T12:{clock}Z INFO request id={request:08x} path=/api/items/{item} status=200\n"
    )


Compress = Callable[[bytes], bytes]
LOG = "".join([line(second) for second in range(5000)]).encode()
SOURCE = "".join([inspect.getsource(module) for module in (subprocess, tarfile, typing)]).encode()
CHECKSUM: dict[int, int] = {zstd.CompressionParameter.checksum_flag: 1}
GZIP_1 = partial(gzip.compress, compresslevel=1)
GZIP_6 = partial(gzip.compress, compresslevel=6)
ISAL_1 = partial(igzip.compress, compresslevel=1)


def variants(data: bytes, functions: dict[str, Compress]) -> dict[str, Callable[[], object]]:
    """Put the size of each result into its name."""
    return {
        f"{name}: {len(compress(data)) / len(data):.1%} of the size": (
            lambda compress=compress: len(compress(data)) < len(data)
        )
        for name, compress in functions.items()
    }


GZIP, ZSTD, ZSTD_CHECKED = (
    gzip.compress(LOG),
    zstd.compress(LOG),
    zstd.compress(LOG, None, CHECKSUM),
)
CASES: dict[str, dict[str, Callable[[], object]]] = {
    "compress log lines": variants(
        LOG,
        {
            "gzip level 1": GZIP_1,
            "gzip level 6": GZIP_6,
            "isal level 1, gzip format": ISAL_1,
            "zstd level 1": partial(zstd.compress, level=1),
            "zstd level 3": zstd.compress,
            "zstd level 3, checksum": partial(zstd.compress, options=CHECKSUM),
            "zstd level 19": partial(zstd.compress, level=19),
        },
    ),
    "compress source code": variants(
        SOURCE,
        {
            "gzip level 1": GZIP_1,
            "gzip level 6": GZIP_6,
            "isal level 1, gzip format": ISAL_1,
            "zstd level 3": zstd.compress,
        },
    ),
    "decompress log lines": {
        "gzip.decompress": lambda: gzip.decompress(GZIP),
        "igzip.decompress": lambda: igzip.decompress(GZIP),
        "zstd.decompress": lambda: zstd.decompress(ZSTD),
        "zstd.decompress, checksum": lambda: zstd.decompress(ZSTD_CHECKED),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants_of_case in CASES.items():
        for name, func in variants_of_case.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

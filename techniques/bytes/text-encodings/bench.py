"""Encode 64 KiB as text and decode it again, on 3.14 and on 3.15."""

import base64
import random
from functools import partial

BUILDS = ["py314", "gil", "ft"]
DATA = random.Random(1).randbytes(64 * 1024)

VARIANTS = {
    "base64.b64encode": partial(base64.b64encode, DATA),
    "base64.b64decode": partial(base64.b64decode, base64.b64encode(DATA)),
    "base64.b32encode": partial(base64.b32encode, DATA),
    "base64.b32decode": partial(base64.b32decode, base64.b32encode(DATA)),
    "base64.b85encode": partial(base64.b85encode, DATA),
    "base64.b85decode": partial(base64.b85decode, base64.b85encode(DATA)),
    "bytes.hex": DATA.hex,
    "bytes.fromhex": partial(bytes.fromhex, DATA.hex()),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

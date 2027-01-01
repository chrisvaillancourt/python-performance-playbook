# /// script
# dependencies = ["pybase64>=1.6"]
# ///
"""Encode 64 KiB as text and decode it again, on 3.14 and on 3.15."""

import base64
import random
from functools import partial

import pybase64

BUILDS = ["py314", "gil", "ft"]
DATA = random.Random(1).randbytes(64 * 1024)
TOKEN = DATA[:32]

VARIANTS = {
    "base64.b64encode": partial(base64.b64encode, DATA),
    "base64.b64encode(data).decode()": lambda: base64.b64encode(DATA).decode(),
    "base64.b64decode": partial(base64.b64decode, base64.b64encode(DATA)),
    "pybase64.b64encode": partial(pybase64.b64encode, DATA),
    "pybase64.b64encode(data).decode()": lambda: pybase64.b64encode(DATA).decode(),
    "pybase64.b64encode_as_string": partial(pybase64.b64encode_as_string, DATA),
    "pybase64.b64decode": partial(pybase64.b64decode, base64.b64encode(DATA)),
    "base64.b64encode, 32 bytes": partial(base64.b64encode, TOKEN),
    "pybase64.b64encode, 32 bytes": partial(pybase64.b64encode, TOKEN),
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

"""Compress 2,000 JSON messages of about 100 bytes one by one, with and without a dictionary."""

import json
import random
import zlib
from collections.abc import Callable
from compression import zstd

try:
    import zstandard
except ImportError:
    zstandard = None

GIL_ONLY = ["zstandard>=0.26"]
random_source = random.Random(1)
KINDS = ["order.created", "order.paid", "order.shipped", "user.login", "user.logout"]


def message(i: int, kinds: list[str] = KINDS) -> bytes:
    clock = f"{i // 3600 % 24:02}:{i // 60 % 60:02}:{i % 60:02}"
    event = {
        "id": random_source.getrandbits(40),
        "event": random_source.choice(kinds),
        "user_id": random_source.randrange(100_000),
        "at": f"2026-12-{i // 86_400 % 31 + 1:02}T{clock}Z",
        "ok": random_source.random() > 0.1,
    }
    return json.dumps(event).encode()


LATER = 10**6  # The measured messages come eleven days after the samples.
SAMPLES = [message(i * 7) for i in range(5000)]
MESSAGES = [message(LATER + i * 7) for i in range(2000)]
DICTIONARY = zstd.train_dict(SAMPLES, 2**13)
ZLIB_DICTIONARY = b"".join(SAMPLES[:300])[-(2**15) :]  # Any bytes will do, so take messages.


def share(packed: list[bytes], messages: list[bytes]) -> str:
    return f"{sum(map(len, packed)) / sum(map(len, messages)):.0%} of the size"


def compress_each(**options) -> list[bytes]:
    return [zstd.compress(item, **options) for item in MESSAGES]


def reuse_compressor(**options) -> list[bytes]:
    compress = zstd.ZstdCompressor(**options).compress
    return [compress(item, zstd.ZstdCompressor.FLUSH_FRAME) for item in MESSAGES]


def copy_zlib_compressor() -> list[bytes]:
    """Prepare the dictionary once, and copy the compressor for each message."""
    prepared = zlib.compressobj(zdict=ZLIB_DICTIONARY)
    packed = []
    for item in MESSAGES:
        compressor = prepared.copy()
        packed.append(compressor.compress(item) + compressor.flush())
    return packed


def one_frame() -> list[bytes]:
    return [zstd.compress(b"\n".join(MESSAGES))]


def sized(name: str, run: Callable[[], list[bytes]]) -> dict[str, Callable[[], bool]]:
    """Put the size into the name, because every variant of a case has to return the same."""
    return {f"{name}: {share(run(), MESSAGES)}": lambda: len(run()) > 0}


PLAIN = reuse_compressor()
WITH_DICTIONARY = reuse_compressor(zstd_dict=DICTIONARY.as_digested_dict)
WITH_ZLIB = copy_zlib_compressor()


def decompress_each(packed: list[bytes], **options) -> list[bytes]:
    return [zstd.decompress(item, **options) for item in packed]


def reuse_decompressor(packed: list[bytes], **options) -> list[bytes]:
    """The `zstandard` package reads any number of frames with one decompressor."""
    assert zstandard is not None
    decompress = zstandard.ZstdDecompressor(**options).decompress
    return [decompress(item) for item in packed]


def decompress_with_zlib() -> list[bytes]:
    return [zlib.decompressobj(zdict=ZLIB_DICTIONARY).decompress(item) for item in WITH_ZLIB]


DECOMPRESS: dict[str, Callable[[], object]] = {
    "zstd.decompress(zstd_dict=d)": lambda: decompress_each(WITH_DICTIONARY, zstd_dict=DICTIONARY),
    "zstd.decompress, no dictionary": lambda: decompress_each(PLAIN),
    "zlib with zdict": decompress_with_zlib,
}
if zstandard:
    SAME_DICTIONARY = zstandard.ZstdCompressionDict(DICTIONARY.dict_content)
    DECOMPRESS |= {
        "zstandard, one ZstdDecompressor(dict_data=d)": lambda: reuse_decompressor(
            WITH_DICTIONARY, dict_data=SAME_DICTIONARY
        ),
        "zstandard, one ZstdDecompressor, no dictionary": lambda: reuse_decompressor(PLAIN),
    }
CASES: dict[str, dict[str, Callable[[], object]]] = {
    "compress": {
        **sized("zstd.compress", compress_each),
        **sized("one ZstdCompressor", reuse_compressor),
        **sized("zstd.compress(zstd_dict=d)", lambda: compress_each(zstd_dict=DICTIONARY)),
        **sized(
            "one ZstdCompressor(zstd_dict=d)",
            lambda: reuse_compressor(zstd_dict=DICTIONARY.as_digested_dict),
        ),
        **sized("zlib with zdict, copies of one compressor", copy_zlib_compressor),
        **sized("all in one frame, no dictionary", one_frame),
    },
    "decompress": DECOMPRESS,
    "train a dictionary of 8 KiB": {
        "from 1,000 messages": lambda: zstd.train_dict(SAMPLES[:1000], 2**13).dict_id > 0,
        "from 5,000 messages": lambda: zstd.train_dict(SAMPLES, 2**13).dict_id > 0,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner(processes=8)  # Each one trains the dictionary first.
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

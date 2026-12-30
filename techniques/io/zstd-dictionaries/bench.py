"""Compress 2,000 JSON messages of about 100 bytes one by one, with and without a dictionary."""

import json
import random
import zlib
from collections.abc import Callable
from compression import zstd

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


def message_with_new_fields(i: int) -> bytes:
    """The same service a year later: two fields were added and the events have new names."""
    event = json.loads(message(i, ["cart.updated", "invoice.sent", "order.returned"]))
    event |= {"region": random_source.choice(["eu-west-1", "us-east-2"]), "schema_version": 4}
    return json.dumps(event).encode()


def log_line(i: int) -> bytes:
    """Another kind of data altogether."""
    path = f"/api/items/{random_source.randrange(5000)}"
    return f"10.0.{i % 256}.7 - GET {path} HTTP/1.1 200 {random_source.randrange(9999)}".encode()


LATER = 10**6  # The measured messages come eleven days after the samples.
SAMPLES = [message(i * 7) for i in range(5000)]
MESSAGES = [message(LATER + i * 7) for i in range(2000)]
CHANGED = [message_with_new_fields(LATER + i * 7) for i in range(2000)]
OTHER = [log_line(i) for i in range(2000)]
SMALL = zstd.train_dict(SAMPLES, 2**10)
MEDIUM = zstd.train_dict(SAMPLES, 2**13)
LARGE = zstd.train_dict(SAMPLES, 2**16)


def share(packed: list[bytes], messages: list[bytes]) -> str:
    return f"{sum(map(len, packed)) / sum(map(len, messages)):.0%} of the size"


def compress_each(messages: list[bytes], **options) -> Callable[[], list[bytes]]:
    return lambda: [zstd.compress(item, **options) for item in messages]


def reuse_compressor(messages: list[bytes], **options) -> Callable[[], list[bytes]]:
    def run() -> list[bytes]:
        compress = zstd.ZstdCompressor(**options).compress
        return [compress(item, zstd.ZstdCompressor.FLUSH_FRAME) for item in messages]

    return run


ZLIB_DICTIONARY = b"".join(SAMPLES[:300])[-(2**15) :]  # Any bytes will do, so take messages.


def zlib_compress() -> list[bytes]:
    packed = []
    for item in MESSAGES:
        compressor = zlib.compressobj(zdict=ZLIB_DICTIONARY)
        packed.append(compressor.compress(item) + compressor.flush())
    return packed


def zlib_copies() -> list[bytes]:
    """Prepare the dictionary once, and copy the compressor for each message."""
    prepared = zlib.compressobj(zdict=ZLIB_DICTIONARY)
    packed = []
    for item in MESSAGES:
        compressor = prepared.copy()
        packed.append(compressor.compress(item) + compressor.flush())
    return packed


ZLIB_PACKED = zlib_compress()


def zlib_decompress() -> int:
    return len([zlib.decompressobj(zdict=ZLIB_DICTIONARY).decompress(item) for item in ZLIB_PACKED])


def sized(name: str, run: Callable, messages: list[bytes]) -> dict[str, Callable[[], int]]:
    return {f"{name}: {share(run(), messages)}": lambda: len(run())}


def decompress_each(packed: list[bytes], **options) -> Callable[[], int]:
    return lambda: len([zstd.decompress(item, **options) for item in packed])


def one_frame() -> list[bytes]:
    return [zstd.compress(b"\n".join(MESSAGES))]


def train(count: int, size: int) -> Callable[[], int]:
    samples = SAMPLES[:count]
    return lambda: zstd.train_dict(samples, size).dict_id > 0


def few_samples(count: int) -> zstd.ZstdDict:
    return zstd.train_dict(SAMPLES[:count], 2**13)


CASES: dict[str, dict[str, Callable[[], int]]] = {
    "compress": {
        **sized("no dictionary", compress_each(MESSAGES), MESSAGES),
        **sized("one ZstdCompressor, no dictionary", reuse_compressor(MESSAGES), MESSAGES),
        **sized("zstd_dict=d, 8 KiB", compress_each(MESSAGES, zstd_dict=MEDIUM), MESSAGES),
        **sized(
            "zstd_dict=d.as_digested_dict, 8 KiB",
            compress_each(MESSAGES, zstd_dict=MEDIUM.as_digested_dict),
            MESSAGES,
        ),
        **sized(
            "one ZstdCompressor, 1 KiB",
            reuse_compressor(MESSAGES, zstd_dict=SMALL.as_digested_dict),
            MESSAGES,
        ),
        **sized(
            "one ZstdCompressor, 8 KiB",
            reuse_compressor(MESSAGES, zstd_dict=MEDIUM.as_digested_dict),
            MESSAGES,
        ),
        **sized(
            "one ZstdCompressor, 64 KiB",
            reuse_compressor(MESSAGES, zstd_dict=LARGE.as_digested_dict),
            MESSAGES,
        ),
        **sized("zlib with zdict, 32 KiB", zlib_compress, MESSAGES),
        **sized("zlib with zdict, copies of one compressor", zlib_copies, MESSAGES),
        f"all in one frame, no dictionary: {share(one_frame(), MESSAGES)}": lambda: (
            len(one_frame()) * 2000
        ),
    },
    "decompress": {
        "no dictionary": decompress_each(compress_each(MESSAGES)()),
        "zstd_dict=d, 8 KiB": decompress_each(
            compress_each(MESSAGES, zstd_dict=MEDIUM)(), zstd_dict=MEDIUM
        ),
        "zstd_dict=d, 64 KiB": decompress_each(
            compress_each(MESSAGES, zstd_dict=LARGE)(), zstd_dict=LARGE
        ),
        "zlib with zdict, 32 KiB": zlib_decompress,
    },
    "messages with new fields": {
        **sized("no dictionary", compress_each(CHANGED), CHANGED),
        **sized(
            "the old dictionary, 8 KiB",
            reuse_compressor(CHANGED, zstd_dict=MEDIUM.as_digested_dict),
            CHANGED,
        ),
        **sized(
            "a new dictionary, 8 KiB",
            reuse_compressor(
                CHANGED,
                zstd_dict=zstd.train_dict(
                    [message_with_new_fields(i * 7) for i in range(5000)], 2**13
                ).as_digested_dict,
            ),
            CHANGED,
        ),
    },
    "dictionary from fewer samples": {
        **sized(
            "8 KiB from 5,000 messages",
            reuse_compressor(MESSAGES, zstd_dict=MEDIUM.as_digested_dict),
            MESSAGES,
        ),
        **sized(
            "8 KiB from 1,000 messages",
            reuse_compressor(MESSAGES, zstd_dict=few_samples(1000).as_digested_dict),
            MESSAGES,
        ),
        **sized(
            "8 KiB from 100 messages",
            reuse_compressor(MESSAGES, zstd_dict=few_samples(100).as_digested_dict),
            MESSAGES,
        ),
    },
    "log lines": {
        **sized("no dictionary", compress_each(OTHER), OTHER),
        **sized(
            "the dictionary for JSON, 8 KiB",
            reuse_compressor(OTHER, zstd_dict=MEDIUM.as_digested_dict),
            OTHER,
        ),
    },
    "train a dictionary": {
        "8 KiB from 1,000 messages": train(1000, 2**13),
        "8 KiB from 5,000 messages": train(5000, 2**13),
        "64 KiB from 5,000 messages": train(5000, 2**16),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner(processes=8)  # Each one trains the dictionaries first.
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

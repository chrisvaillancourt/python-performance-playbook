"""Fill a buffer in 16 steps, then hand the contents off as bytes."""

import io
from collections.abc import Callable
from functools import partial

CHUNKS = 16


def fill(chunk: bytes) -> bytearray:
    buffer = bytearray()
    for _ in range(CHUNKS):
        buffer += chunk
    return buffer


def copy_and_clear(chunk: bytes) -> bytes:
    buffer = fill(chunk)
    data = bytes(buffer)
    buffer.clear()
    return data


def take_bytes(chunk: bytes) -> bytes:
    buffer = fill(chunk)
    return buffer.take_bytes()


def bytes_io(chunk: bytes) -> bytes:
    file = io.BytesIO()
    for _ in range(CHUNKS):
        file.write(chunk)
    return file.getvalue()


def join_chunks(chunk: bytes) -> bytes:
    chunks = []
    for _ in range(CHUNKS):
        chunks.append(chunk)
    return b"".join(chunks)


def make_variants(size: int) -> dict[str, Callable[[], bytes]]:
    chunk = (bytes(range(256)) * 256)[: size // CHUNKS]
    return {
        "bytes(buffer); buffer.clear()": partial(copy_and_clear, chunk),
        "buffer.take_bytes()": partial(take_bytes, chunk),
        "BytesIO, then getvalue()": partial(bytes_io, chunk),
        'b"".join(chunks)': partial(join_chunks, chunk),
    }


CASES = {
    "4 KiB": make_variants(4096),
    "64 KiB": make_variants(64 * 1024),
    "1 MiB": make_variants(1024 * 1024),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

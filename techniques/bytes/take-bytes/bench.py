"""Fill a 1 MiB bytearray from 64 KiB chunks, then hand the contents off as bytes."""

CHUNK = bytes(range(256)) * 256
CHUNKS = 16


def fill() -> bytearray:
    buffer = bytearray()
    for _ in range(CHUNKS):
        buffer += CHUNK
    return buffer


def copy_and_clear() -> bytes:
    buffer = fill()
    data = bytes(buffer)
    buffer.clear()
    return data


def take_bytes() -> bytes:
    buffer = fill()
    return buffer.take_bytes()


def join_chunks() -> bytes:
    chunks = []
    for _ in range(CHUNKS):
        chunks.append(CHUNK)
    return b"".join(chunks)


VARIANTS = {
    "bytes(buffer); buffer.clear()": copy_and_clear,
    "buffer.take_bytes()": take_bytes,
    'b"".join(chunks)': join_chunks,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

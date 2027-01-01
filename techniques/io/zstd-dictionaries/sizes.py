"""How small the messages of bench.py get with other dictionaries, and other messages with it.

uv run --no-project -p 3.15+gil sizes.py
"""

import json
from compression import zstd

from bench import DICTIONARY, LATER, MESSAGES, SAMPLES, message, random_source, share


def message_with_new_fields(i: int) -> bytes:
    """The same service a year later: two fields were added and the events have new names."""
    event = json.loads(message(i, ["cart.updated", "invoice.sent", "order.returned"]))
    event |= {"region": random_source.choice(["eu-west-1", "us-east-2"]), "schema_version": 4}
    return json.dumps(event).encode()


def log_line(i: int) -> bytes:
    """Another kind of data altogether."""
    path = f"/api/items/{random_source.randrange(5000)}"
    return f"10.0.{i % 256}.7 - GET {path} HTTP/1.1 200 {random_source.randrange(9999)}".encode()


def show(title: str, messages: list[bytes], dictionary: zstd.ZstdDict | None = None) -> None:
    compressor = zstd.ZstdCompressor(zstd_dict=dictionary)
    packed = [compressor.compress(item, compressor.FLUSH_FRAME) for item in messages]
    print(f"{title}: {share(packed, messages)}")


def main() -> None:
    for size in (10, 13, 16):
        dictionary = zstd.train_dict(SAMPLES, 2**size)
        show(f"{2**size // 1024} KiB from 5,000 messages", MESSAGES, dictionary)
    for count in (100, 300, 1000):
        dictionary = zstd.train_dict(SAMPLES[:count], 2**13)
        show(f"8 KiB from {count:,} messages", MESSAGES, dictionary)
    changed = [message_with_new_fields(LATER + i * 7) for i in range(2000)]
    new = zstd.train_dict([message_with_new_fields(i * 7) for i in range(5000)], 2**13)
    show("messages with new fields, no dictionary", changed)
    show("messages with new fields, the old dictionary", changed, DICTIONARY)
    show("messages with new fields, a new dictionary", changed, new)
    other = [log_line(i) for i in range(2000)]
    show("log lines, no dictionary", other)
    show("log lines, the dictionary for JSON", other, DICTIONARY)


if __name__ == "__main__":
    main()

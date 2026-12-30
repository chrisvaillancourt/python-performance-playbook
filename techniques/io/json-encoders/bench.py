# /// script
# dependencies = ["msgspec>=0.23"]
# ///
"""Parse and write JSON with the standard library, orjson and msgspec, in two sizes."""

import json
from collections.abc import Callable
from typing import Any

import msgspec

try:
    import orjson
except ImportError:
    orjson = None

GIL_ONLY = ["orjson>=3.13"]


class User(msgspec.Struct):
    id: int
    name: str
    email: str
    active: bool
    balance: float
    tags: list[str]


def make_user(i: int) -> dict[str, Any]:
    return {
        "id": i,
        "name": f"User {i}",
        "email": f"user{i}@example.com",
        "active": i % 3 > 0,
        "balance": i * 1.25,
        "tags": ["new", "eu"] if i % 2 else [],
    }


def parse(data: bytes, shape: Any) -> dict[str, Callable[[], object]]:
    """Return the same plain objects from every variant, except that the last ones are typed."""
    typed = msgspec.json.Decoder(shape)
    untyped = msgspec.json.Decoder()
    count = len(json.loads(data))
    variants: dict[str, Callable[[], object]] = {"json.loads": lambda: len(json.loads(data))}
    if orjson:
        loads = orjson.loads
        variants["orjson.loads"] = lambda: len(loads(data))
    variants["msgspec Decoder"] = lambda: len(untyped.decode(data))

    def decode_typed() -> int:
        value = typed.decode(data)
        return len(value) if isinstance(value, list) else len(value.__struct_fields__)

    variants["msgspec Decoder(Struct), checks types"] = decode_typed
    assert decode_typed() == count
    return variants


def write(value: Any, structs: Any) -> dict[str, Callable[[], object]]:
    """All of them return bytes, because that is what a file or a socket takes."""
    compact = json.JSONEncoder(separators=(",", ":"), ensure_ascii=False).encode
    encoder = msgspec.json.Encoder()
    variants: dict[str, Callable[[], object]] = {
        "json.dumps, then encode": lambda: json.dumps(value).encode()[:1],
        "one JSONEncoder, then encode": lambda: compact(value).encode()[:1],
    }
    if orjson:
        dumps = orjson.dumps
        variants["orjson.dumps"] = lambda: dumps(value)[:1]
    variants["msgspec Encoder"] = lambda: encoder.encode(value)[:1]
    variants["msgspec Encoder, from Struct"] = lambda: encoder.encode(structs)[:1]
    return variants


USERS = [make_user(i) for i in range(2000)]
STRUCTS = [User(**user) for user in USERS]
CASES = {
    "parse 2,000 records": parse(json.dumps(USERS).encode(), list[User]),
    "parse one record": parse(json.dumps(USERS[1]).encode(), User),
    "write 2,000 records": write(USERS, STRUCTS),
    "write one record": write(USERS[1], STRUCTS[1]),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Standard library calls that the 3.15 release notes and changelog call faster than in 3.14."""

import binascii
import copy
import csv
import hashlib
import json
import random
import tempfile
from datetime import date
from functools import partial
from pathlib import Path

BUILDS = ["py314", "gil", "ft"]
random_source = random.Random(1)
WORDS = ["".join(random_source.choices("abcdefgh ", k=40)) for _ in range(1000)]
QUOTES = [f'{word[:20]}"{word[21:]}' for word in WORDS]
NUMBERS = random_source.choices(range(10**6), k=10_000)
RECORDS = [{"id": i, "tags": ["a", "b"], "score": i * 0.5} for i in range(200)]
DIGEST = hashlib.sha256(b"playbook")
BYTES = random_source.randbytes(64 * 1024)
TABLE = bytes(reversed(range(256)))
CSV = "\n".join([f"{i};{i * 2};user{i}" for i in range(200)])
FOLDER = tempfile.TemporaryDirectory()
PATH = Path(FOLDER.name) / "lines.txt"
PATH.write_bytes(b"a short line of text\n" * 10_000)
connect = partial(dict, host="localhost", port=8000)


def binary_lines() -> int:
    with open(PATH, "rb") as file:
        return sum([len(line) for line in file])


def sniff() -> str:
    return csv.Sniffer().sniff(CSV).delimiter


VARIANTS = {
    "json.dumps(list of strings)": lambda: len(json.dumps(WORDS)),
    "json.dumps(strings with a quote)": lambda: len(json.dumps(QUOTES)),
    "json.dumps(records)": lambda: len(json.dumps(RECORDS)),
    "json.loads(list of strings)": partial(json.loads, json.dumps(WORDS)),
    "copy.deepcopy(records)": lambda: len(copy.deepcopy(RECORDS)),
    "sorted(random integers)": lambda: sorted(NUMBERS)[0],
    "hash.hexdigest()": DIGEST.hexdigest,
    "binascii.hexlify(64 KiB)": lambda: binascii.hexlify(BYTES),
    "bytes.hex(64 KiB)": BYTES.hex,
    "bytes.translate(table)": lambda: BYTES.translate(TABLE),
    "for line in binary file": binary_lines,
    "date.today()": lambda: date.today(),
    "partial(f, key=...)(key=...)": lambda: connect(port=9000),
    "csv.Sniffer().sniff(text)": sniff,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

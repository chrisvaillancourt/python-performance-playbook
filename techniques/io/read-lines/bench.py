"""Read a 20,000-line, 1.6 MB log file, line by line and all at once."""

import mmap
import tempfile
from pathlib import Path

LINE = "2026-12-30T12:00:00Z INFO request path=/api/items/{} status=200 took=12ms size=1024\n"
FOLDER = tempfile.TemporaryDirectory()
PATH = Path(FOLDER.name) / "app.log"
PATH.write_text("".join([LINE.format(i) for i in range(20_000)]), encoding="utf-8")


def text_lines() -> int:
    count = 0
    with open(PATH, encoding="utf-8") as file:
        for line in file:
            count += len(line)
    return count


def byte_lines() -> int:
    count = 0
    with open(PATH, "rb") as file:
        for line in file:
            count += len(line)
    return count


def readlines() -> int:
    count = 0
    with open(PATH, encoding="utf-8") as file:
        for line in file.readlines():
            count += len(line)
    return count


def split_lines() -> int:
    count = 0
    for line in PATH.read_text(encoding="utf-8").splitlines(keepends=True):
        count += len(line)
    return count


def mapped_lines() -> int:
    count = 0
    with open(PATH, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        while line := data.readline():
            count += len(line)
    return count


def read_text() -> int:
    return len(PATH.read_text(encoding="utf-8"))


def read_bytes() -> int:
    return len(PATH.read_bytes())


CASES = {
    "line by line": {
        "for line in text file": text_lines,
        "for line in binary file": byte_lines,
        "text file.readlines()": readlines,
        "read_text().splitlines()": split_lines,
        "mmap.readline()": mapped_lines,
    },
    "all at once": {"path.read_text()": read_text, "path.read_bytes()": read_bytes},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

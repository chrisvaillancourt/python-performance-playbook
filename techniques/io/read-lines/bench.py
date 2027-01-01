"""Read a log file of 20,000 lines and 1.6 MB, line by line and all at once."""

import mmap
import tempfile
from collections.abc import Callable
from pathlib import Path

FOLDER = tempfile.TemporaryDirectory()
LINE = "2026-12-30T12:00:00Z INFO request path=/api/items/{} status=200 took=12ms size=1024\n"


def make_file(name: str, line: str) -> Path:
    path = Path(FOLDER.name) / name
    path.write_bytes("".join([line.format(i) for i in range(20_000)]).encode())
    return path


ASCII = make_file("ascii.log", LINE)
UMLAUT = make_file("umlaut.log", LINE.replace("took=12ms", "town=Zürich"))
WINDOWS = make_file("windows.log", LINE.replace("\n", "\r\n"))


def text_lines(path: Path) -> int:
    count = 0
    with open(path, encoding="utf-8") as file:
        for _line in file:
            count += 1
    return count


def byte_lines(path: Path) -> int:
    count = 0
    with open(path, "rb") as file:
        for _line in file:
            count += 1
    return count


def readlines() -> int:
    count = 0
    with open(ASCII, encoding="utf-8") as file:
        for _line in file.readlines():
            count += 1
    return count


def split_lines() -> int:
    count = 0
    for _line in ASCII.read_text(encoding="utf-8").splitlines(keepends=True):
        count += 1
    return count


def mapped_lines() -> int:
    count = 0
    with open(ASCII, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        while data.readline():
            count += 1
    return count


def text_or_bytes(path: Path) -> dict[str, Callable[[], int]]:
    return {
        "for line in text file": lambda: text_lines(path),
        "for line in binary file": lambda: byte_lines(path),
    }


CASES: dict[str, dict[str, Callable[[], int]]] = {
    "line by line": text_or_bytes(ASCII)
    | {
        "text file.readlines()": readlines,
        "read_text().splitlines()": split_lines,
        "mmap.readline()": mapped_lines,
    },
    "one `ü` in each line": text_or_bytes(UMLAUT),
    "lines end in `\\r\\n`": text_or_bytes(WINDOWS),
    "all at once": {
        "path.read_text()": lambda: len(ASCII.read_text(encoding="utf-8")),
        "path.read_bytes()": lambda: len(ASCII.read_bytes()),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

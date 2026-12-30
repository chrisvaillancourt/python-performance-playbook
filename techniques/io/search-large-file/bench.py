"""Find lines in a log of 180 MB, which is in the page cache or has to come from the disk."""

import atexit
import mmap
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

LINES = 2_000_000
CHUNK = 2**20
PATH = Path(tempfile.gettempdir()) / "playbook-search.log"
LINE = "2026-12-30T12:00:00Z INFO request path=/api/items/{:07} status=200 user=alice took=12 ms\n"


def make_file() -> None:
    """Write the file once. The worker processes of pyperf use the one that their parent made."""
    if PATH.exists():
        return
    with open(PATH, "w", encoding="ascii", newline="") as file:
        for start in range(0, LINES, 10_000):
            file.write("".join([LINE.format(i) for i in range(start, start + 10_000)]))
        file.flush()
        os.fsync(file.fileno())  # Otherwise the disk would still be busy during the timing.
    atexit.register(PATH.unlink)


def forget_file() -> None:
    """Drop the file from the page cache, so that the next read comes from the disk."""
    with open(PATH, "rb") as file:
        os.posix_fadvise(file.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


def line_around(data: bytes | mmap.mmap, position: int) -> bytes:
    if position < 0:
        return b""
    end = data.find(b"\n", position)
    return data[data.rfind(b"\n", 0, position) + 1 : end + 1 if end >= 0 else len(data)]


def by_line(needles: list[bytes]) -> list[bytes]:
    found: dict[bytes, bytes] = {}
    missing = needles
    with open(PATH, "rb") as file:
        for line in file:
            for needle in missing:
                if needle in line:
                    found[needle] = line
                    missing = [other for other in needles if other not in found]
                    if not missing:
                        return [found[needle] for needle in needles]
    return [found.get(needle, b"") for needle in needles]


def by_line_with_pattern(needles: list[bytes]) -> list[bytes]:
    """Look for all texts at once, with one regular expression."""
    search = re.compile(b"|".join([re.escape(needle) for needle in needles])).search
    found: dict[bytes, bytes] = {}
    with open(PATH, "rb") as file:
        for line in file:
            if match := search(line):
                found.setdefault(match[0], line)
                if len(found) == len(needles):
                    break
    return [found.get(needle, b"") for needle in needles]


def by_read(needles: list[bytes]) -> list[bytes]:
    data = PATH.read_bytes()
    return [line_around(data, data.find(needle)) for needle in needles]


def by_mmap(needles: list[bytes]) -> list[bytes]:
    with open(PATH, "rb") as file:
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
            return [line_around(data, data.find(needle)) for needle in needles]


def first_lines(pattern: re.Pattern[bytes], data: mmap.mmap, count: int) -> dict[bytes, bytes]:
    found: dict[bytes, bytes] = {}
    for match in pattern.finditer(data):
        found.setdefault(match[0], line_around(data, match.start()))
        if len(found) == count:
            break
    return found


def by_mmap_with_pattern(needles: list[bytes]) -> list[bytes]:
    """Go through the file once, for all texts together."""
    pattern = re.compile(b"|".join([re.escape(needle) for needle in needles]))
    with open(PATH, "rb") as file:
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
            found = first_lines(pattern, data, len(needles))
    return [found.get(needle, b"") for needle in needles]


def by_chunk(needles: list[bytes]) -> list[bytes]:
    """Read 1 MiB at a time, and carry the unfinished last line over to the next chunk."""
    (needle,) = needles
    rest = b""
    with open(PATH, "rb", buffering=0) as file:
        while chunk := file.read(CHUNK):
            data = rest + chunk
            position = data.find(needle)
            if position >= 0 and data.find(b"\n", position) >= 0:
                return [line_around(data, position)]
            rest = data[data.rfind(b"\n") + 1 :]
    return [line_around(rest, rest.find(needle))]


def by_grep(needles: list[bytes]) -> list[bytes]:
    command = ["grep", "-m", "1", "-F", needles[0].decode(), str(PATH)]
    result = subprocess.run(command, capture_output=True, env=os.environ | {"LC_ALL": "C"})
    return [result.stdout]


SINGLE = {
    "for line in file": by_line,
    "path.read_bytes().find": by_read,
    "mmap.find": by_mmap,
    "read 1 MiB at a time, find": by_chunk,
    "grep -m 1 -F": by_grep,
}
SEVERAL = {
    "for line in file": by_line,
    "for line in file, one pattern for all": by_line_with_pattern,
    "path.read_bytes().find": by_read,
    "mmap.find": by_mmap,
    "mmap, one pattern for all": by_mmap_with_pattern,
}


def search(function: Callable, needles: list[bytes], cached: bool = True) -> list[bytes]:
    make_file()
    if not cached:
        forget_file()
    return function(needles)


def make_variants(functions: dict, needles: list[bytes], cached: bool = True) -> dict:
    return {
        name: lambda function=function: search(function, needles, cached)
        for name, function in functions.items()
    }


LAST = [f"/items/{LINES - 10:07} ".encode()]
SAME_START = [f"path=/api/items/{LINES * i // 10 - 10:07} status".encode() for i in range(1, 11)]
# The same lines, but the texts begin at different places: path=, ath=, th=, h=, =/, api and so on.
OFFSETS = (0, 1, 2, 3, 4, 6, 7, 9, 10, 14)
OTHER_STARTS = [text[skip:] for skip, text in zip(OFFSETS, SAME_START, strict=True)]
CASES: dict[str, dict[str, Callable[[], list[bytes]]]] = {
    "one line, near the end": make_variants(SINGLE, LAST),
    "ten texts that start the same": make_variants(SEVERAL, SAME_START),
    "ten texts that start differently": make_variants(SEVERAL, OTHER_STARTS),
    "one line, near the end, not in the cache": make_variants(SINGLE, LAST, cached=False),
}
MEASURE_MEMORY = True

if __name__ == "__main__":
    import pyperf

    if "--worker" not in sys.argv:
        make_file()
    runner = pyperf.Runner(processes=6)
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

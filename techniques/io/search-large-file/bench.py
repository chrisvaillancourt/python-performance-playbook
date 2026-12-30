"""Find lines in a log of 180 MB, which is in the page cache or has to come from the disk."""

import atexit
import mmap
import os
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
    with open(PATH, "rb") as file:
        for line in file:
            for needle in needles:
                if needle in line:
                    found[needle] = line
                    if len(found) == len(needles):
                        return [found[needle] for needle in needles]
    return [found.get(needle, b"") for needle in needles]


def by_read(needles: list[bytes]) -> list[bytes]:
    data = PATH.read_bytes()
    return [line_around(data, data.find(needle)) for needle in needles]


def by_mmap(needles: list[bytes]) -> list[bytes]:
    with open(PATH, "rb") as file:
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
            return [line_around(data, data.find(needle)) for needle in needles]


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
SEVERAL = {name: SINGLE[name] for name in list(SINGLE)[:3]}


def search(function: Callable, needles: list[bytes], cached: bool = True) -> list[bytes]:
    make_file()
    if not cached:
        forget_file()
    return function(needles)


def make_variants(functions: dict, numbers: list[int], cached: bool = True) -> dict:
    needles = [f"/items/{number:07} ".encode() for number in numbers]
    return {
        name: lambda function=function: search(function, needles, cached)
        for name, function in functions.items()
    }


CASES: dict[str, dict[str, Callable[[], list[bytes]]]] = {
    "one line, near the end": make_variants(SINGLE, [LINES - 10]),
    "ten lines, spread over the file": make_variants(
        SEVERAL, [LINES * i // 10 - 10 for i in range(1, 11)]
    ),
    "one line, near the end, not in the cache": make_variants(SINGLE, [LINES - 10], cached=False),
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

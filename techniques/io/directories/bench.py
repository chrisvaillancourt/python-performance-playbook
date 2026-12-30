"""List and measure the files of one folder, and walk a tree of 20 folders."""

import os
import tempfile
from pathlib import Path

FOLDER = tempfile.TemporaryDirectory()
ROOT = Path(FOLDER.name)
for folder in range(20):
    (ROOT / f"folder{folder}").mkdir()
    for file in range(100):
        (ROOT / f"folder{folder}" / f"file{file}.txt").write_bytes(b"text")
ONE = ROOT / "folder0"


def files_pathlib() -> int:
    return sum([1 for path in ONE.iterdir() if path.is_file()])


def files_listdir() -> int:
    return sum([1 for name in os.listdir(ONE) if os.path.isfile(os.path.join(ONE, name))])


def files_scandir() -> int:
    with os.scandir(ONE) as entries:
        return sum([1 for entry in entries if entry.is_file()])


def sizes_pathlib() -> int:
    return sum([path.stat().st_size for path in ONE.iterdir()])


def sizes_scandir() -> int:
    with os.scandir(ONE) as entries:
        return sum([entry.stat().st_size for entry in entries])


def tree_rglob() -> int:
    return sum([1 for _ in ROOT.rglob("*.txt")])


def tree_path_walk() -> int:
    return sum([name.endswith(".txt") for _, _, names in ROOT.walk() for name in names])


def tree_os_walk() -> int:
    return sum([name.endswith(".txt") for _, _, names in os.walk(ROOT) for name in names])


CASES = {
    "count files in a folder": {
        "Path.iterdir(), is_file()": files_pathlib,
        "os.listdir(), isfile()": files_listdir,
        "os.scandir(), is_file()": files_scandir,
    },
    "add up file sizes": {
        "Path.iterdir(), stat()": sizes_pathlib,
        "os.scandir(), stat()": sizes_scandir,
    },
    "find *.txt in a tree": {
        "Path.rglob()": tree_rglob,
        "Path.walk()": tree_path_walk,
        "os.walk()": tree_os_walk,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""List and measure the files of one folder, and find files by name in a tree of 20 folders."""

import os
import tempfile
from collections.abc import Callable
from pathlib import Path

FOLDER = tempfile.TemporaryDirectory()


def make_tree(name: str, every: int) -> Path:
    """Make 20 folders with 100 small files in each. One in `every` files is a .txt file."""
    root = Path(FOLDER.name) / name
    for folder in range(20):
        (root / f"folder{folder}").mkdir(parents=True)
        for file in range(100):
            suffix = "bin" if file % every else "txt"
            (root / f"folder{folder}" / f"file{file}.{suffix}").write_bytes(b"text")
    return root


ALL_TXT, FEW_TXT = make_tree("all", every=1), make_tree("few", every=20)
ONE = ALL_TXT / "folder0"


def files_pathlib() -> int:
    return len([path for path in ONE.iterdir() if path.is_file()])


def files_pathlib_info() -> int:
    return len([path for path in ONE.iterdir() if path.info.is_file()])


def files_listdir() -> int:
    paths = [os.path.join(ONE, name) for name in os.listdir(ONE)]
    return len([path for path in paths if os.path.isfile(path)])


def files_scandir() -> int:
    with os.scandir(ONE) as entries:
        return len([entry.path for entry in entries if entry.is_file()])


def files_scandir_pathlib() -> int:
    with os.scandir(ONE) as entries:
        return len([Path(entry.path) for entry in entries if entry.is_file()])


def sizes_pathlib() -> int:
    return sum([path.stat().st_size for path in ONE.iterdir()])


def sizes_scandir() -> int:
    with os.scandir(ONE) as entries:
        return sum([entry.stat().st_size for entry in entries])


def find_rglob(root: Path) -> int:
    return len(list(root.rglob("*.txt")))


def find_path_walk(root: Path) -> int:
    paths = [
        folder / name for folder, _, names in root.walk() for name in names if name.endswith(".txt")
    ]
    return len(paths)


def find_os_walk(root: Path) -> int:
    paths = [
        os.path.join(folder, name)
        for folder, _, names in os.walk(root)
        for name in names
        if name.endswith(".txt")
    ]
    return len(paths)


def find_os_walk_f_string(root: Path) -> int:
    paths = [
        f"{folder}/{name}"
        for folder, _, names in os.walk(root)
        for name in names
        if name.endswith(".txt")
    ]
    return len(paths)


def find(root: Path) -> dict[str, Callable[[], int]]:
    return {
        "Path.rglob()": lambda: find_rglob(root),
        "Path.walk(), folder / name": lambda: find_path_walk(root),
        "os.walk(), os.path.join()": lambda: find_os_walk(root),
        "os.walk(), f-string": lambda: find_os_walk_f_string(root),
    }


CASES: dict[str, dict[str, Callable[[], int]]] = {
    "list the files of a folder": {
        "Path.iterdir(), is_file()": files_pathlib,
        "Path.iterdir(), info.is_file()": files_pathlib_info,
        "os.listdir(), isfile()": files_listdir,
        "os.scandir(), is_file()": files_scandir,
        "os.scandir(), is_file(), Path()": files_scandir_pathlib,
    },
    "add up file sizes": {
        "Path.iterdir(), stat()": sizes_pathlib,
        "os.scandir(), stat()": sizes_scandir,
    },
    "find *.txt, every file matches": find(ALL_TXT),
    "find *.txt, 1 file in 20 matches": find(FEW_TXT),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Build 1,000 file paths below one folder."""

import os
from pathlib import Path

BASE = Path("/srv/app/data")
BASE_TEXT = str(BASE)
NAMES = [f"file{i}.txt" for i in range(1000)]


def with_path() -> list[str]:
    return [str(BASE / "users" / name) for name in NAMES]


def with_join() -> list[str]:
    return [os.path.join(BASE_TEXT, "users", name) for name in NAMES]


def with_f_string() -> list[str]:
    folder = str(BASE / "users")
    return [f"{folder}/{name}" for name in NAMES]


VARIANTS = {
    "str(base / 'users' / name)": with_path,
    "os.path.join(base, 'users', name)": with_join,
    'f"{folder}/{name}"': with_f_string,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

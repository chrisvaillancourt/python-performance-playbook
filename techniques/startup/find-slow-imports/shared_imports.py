"""Compare the cumulative time that importtime shows for a module with what the start saves.

uv run techniques/startup/find-slow-imports/shared_imports.py
"""

import statistics
import subprocess
import sys
import time

ROUNDS = 15
PAIRS = {"unittest.mock": "asyncio", "urllib.request": "asyncio, http.server", "logging": "asyncio"}


def start(modules: str) -> float:
    """Return how many milliseconds a fresh interpreter takes to import the modules."""
    begin = time.perf_counter()
    subprocess.run([sys.executable, "-c", f"import {modules}"], check=True)
    return (time.perf_counter() - begin) * 1000


def cumulative(modules: str, name: str) -> float:
    """Return the milliseconds in the second column for one module."""
    command = [sys.executable, "-X", "importtime", "-c", f"import {modules}"]
    output = subprocess.run(command, capture_output=True, text=True, check=True).stderr
    columns = [line.split("|") for line in output.splitlines()]
    return next(int(c[1]) / 1000 for c in columns if len(c) == 3 and c[2].strip() == name)


def main() -> None:
    for name, others in PAIRS.items():
        both = f"{name}, {others}"
        shown, with_it, without = [], [], []
        for _ in range(ROUNDS):
            shown.append(cumulative(both, name))
            with_it.append(start(both))
            without.append(start(others))
        saved = statistics.median(with_it) - statistics.median(without)
        print(f"{name}, before {others}: ", end="")
        print(f"{statistics.median(shown):.1f} ms shown, {saved:.1f} ms saved without it")


if __name__ == "__main__":
    main()

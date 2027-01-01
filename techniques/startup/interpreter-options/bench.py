"""Start an interpreter with options that are said to make it faster, and without .pyc files."""

import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from functools import cache
from pathlib import Path


def start(*options: str, code: str = "pass", env: dict[str, str] | None = None) -> int:
    command = [sys.executable, *options, "-c", code]
    return subprocess.run(command, check=True, env=env).returncode


@cache
def environment(compiled: str) -> dict[str, str]:
    """Let Python read .pyc files only from a folder that was filled with these options before.

    It can't write new ones, as on a read-only disk. The folder stays for the next process.
    """
    folder = Path(tempfile.gettempdir(), f"playbook-{sys.implementation.cache_tag}{compiled}")
    env = os.environ | {"PYTHONPYCACHEPREFIX": str(folder)}
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    if compiled != "-none":
        start(*compiled.split(), code="import asyncio", env=env)
    return env | {"PYTHONDONTWRITEBYTECODE": "1"}


def import_asyncio(compiled: str, *options: str) -> Callable[[], int]:
    return lambda: start(*options, code="import asyncio", env=environment(compiled))


CASES = {
    "empty program": {
        "python": lambda: start(),
        "python -I": lambda: start("-I"),
        "python -S": lambda: start("-S"),
        "python -OO": lambda: start("-OO"),
    },
    "`import asyncio`": {
        "python, .pyc files exist": import_asyncio(""),
        "python -OO, its own .pyc files exist": import_asyncio("-OO", "-OO"),
        "python -OO, only normal .pyc files exist": import_asyncio("", "-OO"),
        "python, no .pyc files": import_asyncio("-none"),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

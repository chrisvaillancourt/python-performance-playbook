"""Run command-line tools from the standard library with every import lazy."""

import subprocess
import sys
from collections.abc import Callable


def run(*command: str) -> int:
    return subprocess.run([sys.executable, *command], capture_output=True, check=True).returncode


def make_variants(*command: str) -> dict[str, Callable[[], int]]:
    return {
        "as written": lambda: run(*command),
        "-X lazy_imports=all": lambda: run("-X", "lazy_imports=all", *command),
    }


CASES = {
    "`python -m asyncio --help`": make_variants("-m", "asyncio", "--help"),
    "`python -m unittest --help`": make_variants("-m", "unittest", "--help"),
    "`python -m json --help`": make_variants("-m", "json", "--help"),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

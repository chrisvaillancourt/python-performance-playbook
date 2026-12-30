"""Import asyncio in a fresh interpreter, with and without -X importtime."""

import subprocess
import sys


def start(*options: str) -> int:
    command = [sys.executable, *options, "-c", "import asyncio"]
    return subprocess.run(command, capture_output=True, check=True).returncode


VARIANTS = {
    'python -c "import asyncio"': lambda: start(),
    "python -X importtime ...": lambda: start("-X", "importtime"),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

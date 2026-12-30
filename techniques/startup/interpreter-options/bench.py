"""Start an interpreter that does nothing, with options that are said to make it faster."""

import subprocess
import sys


def start(*options: str) -> int:
    return subprocess.run([sys.executable, *options, "-c", "pass"], check=True).returncode


VARIANTS = {
    "python": lambda: start(),
    "python -I": lambda: start("-I"),
    "python -S": lambda: start("-S"),
    "python -OO": lambda: start("-OO"),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

"""Startup of a command that has heavy imports at the top but doesn't use them on this run."""

import subprocess
import sys

MODULES = "asyncio, email.message, http.client, sqlite3, unittest.mock, xml.dom.minidom"
USE_ALL = "asyncio.run, email.message.Message, http.client.OK, sqlite3.connect, unittest.mock.Mock"


def start(code: str) -> str:
    command = [sys.executable, "-I", "-c", f"{code}\nprint('tool 1.0')"]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout


def eager() -> str:
    return start(f"import {MODULES}")


def lazy_unused() -> str:
    return start(f"lazy import {MODULES}")


def lazy_used() -> str:
    return start(f"lazy import {MODULES}\n{USE_ALL}, xml.dom.minidom.parseString")


VARIANTS = {
    "import, unused": eager,
    "lazy import, unused": lazy_unused,
    "lazy import, all used": lazy_used,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

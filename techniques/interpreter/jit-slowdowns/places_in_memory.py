"""Does it matter where the JIT puts its code? Linux only, and it needs a C compiler.

    uv run --no-project -p 3.15+gil --with pyperf places_in_memory.py

Runs the first case of bench.py with the JIT's code at different places, see spread_code.c.
"""

import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
COPIES = (1, 100, 300)
SETTINGS = {
    "default build": {"PYTHON_JIT": "0"},
    "JIT": {"PYTHON_JIT": "1"},
    "JIT, in one block": {"PYTHON_JIT": "1", "SPREAD": "1"},
    "JIT, in huge pages": {"PYTHON_JIT": "1", "SPREAD": "3"},
    "JIT, starts shifted": {"PYTHON_JIT": "1", "SPREAD": "5"},
}


def nanoseconds(copies: int) -> float:
    """Return the median time of one call, after a warm-up of two seconds."""
    from bench import CALL_SITES, ROUNDS, call_copies

    end = time.perf_counter() + 2
    while time.perf_counter() < end:
        call_copies(copies)
    times = []
    for _ in range(100):
        start = time.perf_counter()
        call_copies(copies)
        times.append(time.perf_counter() - start)
    return statistics.median(times) / (CALL_SITES * ROUNDS) * 1e9


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        library = Path(folder) / "spread.so"
        source = HERE / "spread_code.c"
        subprocess.run(["cc", "-O2", "-shared", "-fPIC", source, "-o", library, "-ldl"], check=True)
        print("|", " | ".join(["Time of one call", *[f"{n} copies" for n in COPIES]]), "|")
        print("|---" * (len(COPIES) + 1) + "|")
        for name, settings in SETTINGS.items():
            preload = {"LD_PRELOAD": str(library)} if "SPREAD" in settings else {}
            cells = []
            for copies in COPIES:
                times = []
                for _ in range(3):
                    command = [sys.executable, __file__, str(copies)]
                    environment = os.environ | settings | preload
                    result = subprocess.run(
                        command, env=environment, capture_output=True, text=True
                    )
                    times.append(float(result.stdout))
                cells.append(f"{statistics.median(times):.0f} ns")
            print("|", " | ".join([name, *cells]), "|", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(nanoseconds(int(sys.argv[1])))
    else:
        main()

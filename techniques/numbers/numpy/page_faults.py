"""Show that the JIT slows NumPy down through memory, not the calculation. Linux only.

    uv run --no-project -p 3.15+gil --with numpy --with pyperf page_faults.py

Runs the case with 100,000 numbers as scripts/bench.py does, in a worker process of pyperf, and
counts the page faults. Each of them means that the process had to ask the kernel for memory. The
last setting tells the C library to keep the memory of freed arrays.
"""

import os
import re
import resource
import subprocess
import sys
from pathlib import Path

from bench import CASES

HERE = Path(__file__).parent
CASE = "100,000 numbers"
ROUNDS, CALLS = 5, 2000
KEEP = {"MALLOC_TRIM_THRESHOLD_": str(2**28), "MALLOC_MMAP_THRESHOLD_": str(2**28)}
NEW_ARRAYS, ONE_BUFFER = "a * 2.0 + 1.0", "both steps with out=buffer"
SETTINGS = [
    ("JIT off", NEW_ARRAYS, {"PYTHON_JIT": "0"}),
    ("JIT on", NEW_ARRAYS, {"PYTHON_JIT": "1"}),
    ("JIT on, memory kept", NEW_ARRAYS, {"PYTHON_JIT": "1"} | KEEP),
    ("JIT on", ONE_BUFFER, {"PYTHON_JIT": "1"}),
]


def measure(variant: str, calls: int, settings: dict[str, str]) -> tuple[str, int]:
    """Return what pyperf reports, and the page faults of the whole process."""
    task = [(case, name) for case in CASES for name in CASES[case]].index((CASE, variant))
    command = [sys.executable, "bench.py", "--worker", f"--worker-task={task}"]
    command += [f"--values={ROUNDS}", "--warmups=0", f"--loops={calls}"]
    before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_minflt
    result = subprocess.run(
        command, cwd=HERE, env=os.environ | settings, capture_output=True, text=True, check=True
    )
    faults = resource.getrusage(resource.RUSAGE_CHILDREN).ru_minflt - before
    found = re.search(r"Mean.*?: ([\d.]+ \ws)", result.stdout)
    assert found, result.stdout
    return found[1], faults


def main() -> None:
    for title, variant, settings in SETTINGS:
        _, start = measure(variant, 1, settings)
        time, faults = measure(variant, CALLS, settings)
        per_call = round((faults - start) / (ROUNDS * CALLS))
        print(f"{variant}, {title}: {time}, {per_call} page faults for each call")


if __name__ == "__main__":
    main()

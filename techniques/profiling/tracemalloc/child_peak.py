"""Show that ru_maxrss of a process starts with the peak of the process that started it (Linux).

uv run techniques/profiling/tracemalloc/child_peak.py
"""

import subprocess
import sys

CHILD = """
import resource
print(f"ru_maxrss {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MiB", end=", ")
for line in open("/proc/self/status"):
    if line.startswith("VmHWM"):
        print(f"VmHWM {int(line.split()[1]) / 1024:.0f} MiB")
"""


def child() -> str:
    command = [sys.executable, "-c", CHILD]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


if __name__ == "__main__":
    print("from a small parent:            ", child())
    data = bytearray(600 * 2**20)
    print("from a parent that holds 600 MiB:", child())

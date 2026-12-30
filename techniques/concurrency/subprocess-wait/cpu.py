"""Print the CPU time this process spends on waiting two seconds for a child, and what it calls.

uv run --no-project -p 3.14 cpu.py
uv run --no-project -p 3.15 cpu.py
"""

import resource
import statistics
import subprocess
import sys
import time

COMMAND = ["sleep", "2"]


def measure(timeout: float | None) -> tuple[float, int]:
    """Return the milliseconds of CPU time and how often the process went to sleep and woke up."""
    process = subprocess.Popen(COMMAND)
    time.sleep(0.1)  # Leaves out the cost of starting the child.
    before, start = resource.getrusage(resource.RUSAGE_SELF), time.process_time()
    process.wait(timeout=timeout)
    used = time.process_time() - start
    after = resource.getrusage(resource.RUSAGE_SELF)
    return used * 1000, after.ru_nvcsw - before.ru_nvcsw


if __name__ == "__main__":
    print(sys.version.split()[0])
    for timeout in (None, 60):
        runs = [measure(timeout) for _ in range(5)]
        used, wakeups = (statistics.median(values) for values in zip(*runs, strict=True))
        print(f"wait(timeout={timeout}): {used:.2f} ms of CPU time, {wakeups} wake-ups")

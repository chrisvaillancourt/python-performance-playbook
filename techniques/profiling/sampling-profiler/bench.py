"""Time one program alone and under each profiler. Only the program's own work is timed."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

WORKLOAD = str(Path(__file__).parent / "workload.py")


def run(*profiler: str) -> tuple[int, float]:
    """Return what the program computed, and the seconds it measured for itself."""
    command = [sys.executable, *profiler, WORKLOAD]
    output = subprocess.run(command, capture_output=True, text=True, check=True).stderr
    line = next(line for line in output.splitlines() if line.startswith("workload "))
    _, result, seconds = line.split()
    return int(result), float(seconds)


OPTIONS = {
    "no profiler": [],
    "profiling.sampling, 1 kHz": ["-m", "profiling.sampling", "run"],
    "profiling.sampling, 10 kHz": ["-m", "profiling.sampling", "run", "-r", "10khz"],
    "profiling.tracing": ["-m", "profiling.tracing"],
}


def result_of(options: list[str]) -> Callable[[], int]:
    return lambda: run(*options)[0]


def seconds_of(options: list[str]) -> Callable[[int], float]:
    return lambda loops: sum([run(*options)[1] for _ in range(loops)])


VARIANTS = {name: result_of(options) for name, options in OPTIONS.items()}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, options in OPTIONS.items():
        runner.bench_time_func(name, seconds_of(options))

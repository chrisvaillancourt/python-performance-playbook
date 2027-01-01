"""Time one program alone and under each profiler. Only the program's own work is timed."""

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

WORKLOAD = str(Path(__file__).parent / "workload.py")
CAN_PIN = hasattr(os, "sched_setaffinity")  # Not on macOS.


def run(options: list[str], one_cpu: bool) -> tuple[int, float]:
    """Return what the program computed, and the seconds it measured for itself."""
    command = [sys.executable, *options, WORKLOAD]
    cpus = os.sched_getaffinity(0) if CAN_PIN else set()
    if one_cpu:
        os.sched_setaffinity(0, {max(cpus)})  # The program and its profiler inherit this.
    try:
        output = subprocess.run(command, capture_output=True, text=True, check=True).stderr
    finally:
        if one_cpu:
            os.sched_setaffinity(0, cpus)
    line = next(line for line in output.splitlines() if line.startswith("workload "))
    _, result, seconds = line.split()
    return int(result), float(seconds)


SAMPLING = ["-m", "profiling.sampling", "run", "-a"]
OPTIONS = {
    "no profiler": [],
    "profiling.sampling, 1 kHz": SAMPLING,
    "profiling.sampling, 10 kHz": [*SAMPLING, "-r", "10khz"],
    "profiling.tracing": ["-m", "profiling.tracing"],
}
PLACES = {"a CPU for the profiler": False} | ({"one CPU for both": True} if CAN_PIN else {})


def result_of(options: list[str], one_cpu: bool) -> Callable[[], int]:
    return lambda: run(options, one_cpu)[0]


def seconds_of(options: list[str], one_cpu: bool) -> Callable[[int], float]:
    return lambda loops: sum([run(options, one_cpu)[1] for _ in range(loops)])


CASES = {
    case: {name: result_of(options, one_cpu) for name, options in OPTIONS.items()}
    for case, one_cpu in PLACES.items()
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, one_cpu in PLACES.items():
        for name, options in OPTIONS.items():
            func = seconds_of(options, one_cpu)
            metadata = {"case": case, "variant": name}
            runner.bench_time_func(f"{case}: {name}", func, metadata=metadata)

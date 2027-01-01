"""Show which share of the time each profiler gives to `score`, the function with the hot loop.

uv run techniques/profiling/sampling-profiler/shares.py
"""

import marshal
import subprocess
import sys
import tempfile
from pathlib import Path

WORKLOAD = str(Path(__file__).parent / "workload.py")
PROFILERS = {
    "sampling, 10 kHz": ["profiling.sampling", "run", "-r", "10khz", "--pstats"],
    "tracing": ["profiling.tracing"],
}


def share(profiler: list[str]) -> float:
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder, "profile")
        command = [sys.executable, "-m", *profiler, "-o", str(file), WORKLOAD]
        subprocess.run(command, capture_output=True, check=True)
        stats = marshal.loads(file.read_bytes())
    # The keys are (file, line, function). The third value is the time in the function itself.
    times = {key: values[2] for key, values in stats.items() if len(key) == 3}
    return sum([time for key, time in times.items() if key[2] == "score"]) / sum(times.values())


if __name__ == "__main__":
    for name, profiler in PROFILERS.items():
        print(name, *[f"{share(profiler):.0%}" for _ in range(3)])

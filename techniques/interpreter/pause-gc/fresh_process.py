"""Build records once in a fresh process, as a program does: with the collector on, off, or paused.

uv run techniques/interpreter/pause-gc/fresh_process.py
uv run --no-project -p 3.15t techniques/interpreter/pause-gc/fresh_process.py
"""

import gc
import statistics
import subprocess
import sys
import time

SIZES = [50_000, 1_000_000]
WAYS = ["gc on", "gc.disable()", "gc.disable(), then collect and freeze"]
ROUNDS = 9


def build(way: str, count: int) -> float:
    """Return how many milliseconds the records take, with what the collector does afterwards."""
    start = time.perf_counter()
    if way != "gc on":
        gc.disable()
    records = [{"id": i, "tags": [i]} for i in range(count)]
    if way.endswith("freeze"):
        gc.enable()
        gc.collect()
        gc.freeze()
    took = (time.perf_counter() - start) * 1000
    assert len(records) == count
    return took


def main() -> None:
    for count in SIZES:
        times: dict[str, list[float]] = {way: [] for way in WAYS}
        for _ in range(ROUNDS):  # The ways take turns, so that a busy moment hits all of them.
            for way in WAYS:
                command = [sys.executable, __file__, way, str(count)]
                output = subprocess.run(command, capture_output=True, text=True, check=True).stdout
                times[way].append(float(output))
        baseline = statistics.median(times["gc on"])
        for way in WAYS:
            median = statistics.median(times[way])
            print(f"{count:,} records, {way}: {median:.1f} ms, {baseline / median:.2f}× faster")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(build(sys.argv[1], int(sys.argv[2])))
    else:
        main()

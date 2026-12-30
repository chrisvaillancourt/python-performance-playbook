"""Start four workers in a program with heavy imports, run a task in each and stop them.

Every measurement runs app.py in a fresh process, because the fork server lives as long as the
program does. app.py reports the time of its pool, without its own start.
"""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

APP = Path(__file__).parent / "app.py"
STARTS = {
    "fork": "fork",
    "forkserver, the default": "forkserver",
    "forkserver with a preload of heavy.py": "preload",
    "spawn": "spawn",
    "InterpreterPoolExecutor": "interpreters",
    "ThreadPoolExecutor": "threads",
}


def pool_times(*arguments: str) -> list[float]:
    """Return the seconds that the first and the second pool of one program took."""
    command = [sys.executable, str(APP), *arguments]
    result = subprocess.run(command, stdout=subprocess.PIPE, text=True, check=True)
    return [float(line) for line in result.stdout.split()]


# How app.py imports heavy.py, whether the tasks use it, and which of the two pools to time.
SITUATIONS = {
    "import at the top, tasks use it": ("top", "1", 0),
    "lazy import, tasks use it": ("lazy", "1", 0),
    "lazy import, tasks don't use it": ("lazy", "0", 0),
    "second pool, import at the top": ("top", "1", 1),
}


def make_variants(how: str, use: str, pool: int) -> dict[str, Callable[[], float]]:
    return {
        name: lambda start=start: pool_times(start, how, use)[pool]
        for name, start in STARTS.items()
    }


TIMES = {situation: make_variants(*settings) for situation, settings in SITUATIONS.items()}
CASES = {
    situation: {name: lambda measure=measure: measure() > 0 for name, measure in variants.items()}
    for situation, variants in TIMES.items()
}

if __name__ == "__main__":
    import pyperf

    def add_up(measure: Callable[[], float]) -> Callable[[int], float]:
        return lambda loops: sum([measure() for _ in range(loops)])

    runner = pyperf.Runner(processes=10, loops=1)  # A loop costs more than the time it returns.
    for case, variants in TIMES.items():
        for name, measure in variants.items():
            metadata = {"case": case, "variant": name}
            runner.bench_time_func(f"{case}: {name}", add_up(measure), metadata=metadata)

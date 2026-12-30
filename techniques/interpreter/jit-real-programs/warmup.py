"""Compare the JIT with the default build from the start of the process, for each job in bench.py.

    uv run --no-project -p 3.15+gil --with-requirements bench.py warmup.py [seconds] [name]

Prints how much work each build finished in the first two seconds and in the last quarter,
after how many seconds the JIT had caught up, and how much machine code it held at the end.
"""

import json
import math
import os
import statistics
import subprocess
import sys
import time

START = time.perf_counter()
EARLY = 2  # Seconds. Importing sympy takes more than one.


def machine_code_size(pid: int | str = "self") -> int:
    """Add up the executable memory that belongs to no file, which is where the JIT writes."""
    size = 0
    with open(f"/proc/{pid}/maps") as maps:
        for line in maps:
            addresses, permissions, *_, inode_or_name = line.split()
            if permissions == "r-xp" and (inode_or_name == "0" or "jit" in inode_or_name):
                start, _, end = addresses.partition("-")
                size += int(end, 16) - int(start, 16)
    return size


def record(name: str, seconds: float) -> None:
    from bench import VARIANTS

    run, finished = VARIANTS[name], []
    while not finished or finished[-1] < seconds:
        run()
        finished.append(time.perf_counter() - START)
    print(json.dumps({"finished": finished, "code": machine_code_size()}))


def measure(name: str, seconds: float, jit: bool) -> dict:
    command = [sys.executable, __file__, "--record", name, str(seconds)]
    env = os.environ | {"PYTHON_JIT": str(int(jit))}
    return json.loads(subprocess.run(command, env=env, capture_output=True, check=True).stdout)


def jobs_until(finished: list[float], second: float) -> int:
    return sum(moment <= second for moment in finished)


def caught_up(default: list[float], jit: list[float]) -> float:
    """Find the second after which the JIT run always had at least as much work done."""
    behind = 0.0
    for count, moment in enumerate(default, 1):
        if count > len(jit) or jit[count - 1] > moment * 1.005:  # half a percent is a tie
            behind = moment
    return math.inf if behind > default[-1] * 0.95 else behind


def main() -> None:
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 15
    from bench import VARIANTS

    print("| Job | First 2 seconds | Last quarter | JIT caught up after | Machine code |")
    print("|---|---|---|---|---|")
    for name in sys.argv[2:] or VARIANTS:
        early, late, moments, sizes = [], [], [], []
        for _ in range(3):
            default, jit = (measure(name, seconds, enabled) for enabled in (False, True))
            a, b = default["finished"], jit["finished"]
            early.append(jobs_until(b, EARLY) / jobs_until(a, EARLY))
            quarter = seconds * 0.75
            late.append((len(b) - jobs_until(b, quarter)) / (len(a) - jobs_until(a, quarter)))
            moments.append(caught_up(a, b))
            sizes.append(jit["code"])
        moment = statistics.median(moments)
        cells = [
            name,
            *[f"{statistics.median(ratios):.2f}×" for ratios in (early, late)],
            "never" if moment == math.inf else f"{moment:.1f} s",
            f"{statistics.median(sizes) / 2**20:.1f} MiB",
        ]
        print("|", " | ".join(cells), "|", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--record"]:
        record(sys.argv[2], float(sys.argv[3]))
    else:
        main()

"""Count the functions that together take 80% of the time, for each job in bench.py.

    uv run --no-project -p 3.15+gil --with-requirements bench.py flatness.py [name]

It uses the sampling profiler on the default build, and counts the time in the function itself.
"""

import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
SHARE = 0.8


def self_time(name: str) -> Counter[str]:
    """Return the samples of each function while it was at the top of the stack."""
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "stacks.txt"
        command = [sys.executable, "-m", "profiling.sampling", "run", "--collapsed"]
        command += ["-o", str(output), str(HERE / "warmup.py"), "--record", name, "4"]
        subprocess.run(command, capture_output=True, check=True)
        samples: Counter[str] = Counter()
        for line in output.read_text(errors="replace").splitlines():
            stack, _, count = line.rpartition(" ")
            # The profiler reads memory while it changes, so a few names are garbage.
            if count.isascii() and count.isdecimal() and "importlib" not in stack:
                function, _, _ = stack.rpartition(";")[2].rpartition(":")  # Without the line.
                samples[function] += int(count)
    return samples


def main() -> None:
    from bench import VARIANTS

    for name in sys.argv[1:] or VARIANTS:
        samples = self_time(name)
        wanted, functions = samples.total() * SHARE, 0
        for _, count in samples.most_common():
            wanted -= count
            functions += 1
            if wanted <= 0:
                break
        print(f"{name}: {functions} functions", flush=True)


if __name__ == "__main__":
    main()

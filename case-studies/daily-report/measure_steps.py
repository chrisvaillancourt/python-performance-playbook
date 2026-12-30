"""Apply the patches in steps/ one after another, and time the report after each of them.

A patch whose name ends in "-dropped" is measured, but the next one doesn't build on it. The last
rows are the programs in agents/. "±" is half the distance between the fastest and the slowest run.

    uv run --no-project -p 3.15+gil measure_steps.py [RUNS]

Every run is a fresh process, so the times include starting Python and the imports. The versions
take turns, so that a slow minute of the machine hits all of them.
"""

import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import make_data

HERE = Path(__file__).parent


def make_versions(folder: Path) -> dict[str, Path]:
    """Write one copy of the program for each step, with all patches up to that step."""
    versions = {"original": folder / "00.py"}
    shutil.copy(HERE / "report.py", versions["original"])
    current = versions["original"].read_text()
    for patch in sorted((HERE / "steps").glob("*.patch")):
        work = folder / "report.py"
        work.write_text(current)
        subprocess.run(["patch", "-s", str(work), str(patch)], check=True)
        versions[patch.stem] = folder / f"{patch.stem}.py"
        versions[patch.stem].write_text(work.read_text())
        if not patch.stem.endswith("-dropped"):
            current = work.read_text()
    for program in sorted((HERE / "agents").glob("*.py")):
        versions[f"agents/{program.name}"] = Path(shutil.copy(program, folder))
    return versions


def run(program: Path, data: Path, **environment: str) -> tuple[float, bytes]:
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, str(program), str(data)],
        env=os.environ | environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    return time.perf_counter() - start, result.stdout


def main(runs: int = 7) -> None:
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        make_data.main(folder / "data")
        versions = make_versions(folder)
        expected = run(versions["original"], folder / "data")[1]
        times: dict[str, list[float]] = {step: [] for step in versions}
        for _ in range(runs):
            for step, program in versions.items():
                seconds, output = run(program, folder / "data")
                assert output == expected, f"{step} changed the report"
                times[step].append(seconds)
    print("| Step | Time | This step | So far |\n|---|---|---|---|")
    first = previous = statistics.median(times["original"])
    for step, seconds in times.items():
        middle = statistics.median(seconds)
        spread = (max(seconds) - min(seconds)) / middle
        print(
            f"| {step} | {middle:.2f} s ±{spread / 2:.0%} "
            f"| {previous / middle:.2f}× | {first / middle:.2f}× |"
        )
        if not step.endswith("-dropped"):
            previous = middle


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))

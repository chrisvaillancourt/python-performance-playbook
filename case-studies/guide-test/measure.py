"""Check the finished programs of the test, and time them in turns.

uv run --no-project -p 3.15+gil measure.py check results      is the output that of the original?
uv run --no-project -p 3.15+gil measure.py time results       the median times of 11 rounds
uv run --no-project -p 3.15+gil measure.py time results 2     the same with other data

The folder has one folder for each run with its program.py, and RUN.txt if it needs other options.
Its key.json says which program each run started from, and whether it had the guide. The input for
the programs is written to inputs/ beside this file, and the times to a new file in the folder.
"""

import hashlib
import json
import os
import random
import re
import shlex
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROUNDS = 11


def find_python(name: str) -> str:
    command = ["uv", "python", "find", "--no-project", name]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


PYTHONS = {name: find_python(name) for name in ("3.15+gil", "3.15t")}


def read_command(run: Path) -> tuple[list[str], dict[str, str]]:
    """Return the command of a run without `uv run`, which takes some time itself."""
    file = run / "RUN.txt"
    words = shlex.split(file.read_text("utf-8")) if file.exists() else []
    variables = dict(word.split("=", 1) for word in words if re.match(r"[A-Z_]+=", word))
    python = PYTHONS["3.15t" if "3.15t" in words else "3.15+gil"]
    options = words[words.index("python") + 1 : words.index("program.py")] if words else []
    return [python, *options, str(run / "program.py")], variables


def execute(run: Path, data: Path) -> tuple[float, float, str]:
    """Return the elapsed time, the CPU time of all processes and a hash of the output."""
    command, variables = read_command(run)
    before = os.times()
    start = time.perf_counter()
    result = subprocess.run([*command, f"{data}/"], capture_output=True, env=os.environ | variables)
    elapsed = time.perf_counter() - start
    after = os.times()
    cpu = (
        after.children_user + after.children_system - before.children_user - before.children_system
    )
    output = hashlib.sha256(result.stdout).hexdigest()[:12] if result.returncode == 0 else "failed"
    return elapsed, cpu, output


def make_inputs() -> dict[str, dict[str, Path]]:
    """Write three large inputs and the small ones for both programs, if they aren't there yet."""
    inputs: dict[str, dict[str, Path]] = {}
    for program in ("search", "warehouse"):
        folder = HERE / "inputs" / program
        original = HERE / "programs" / program
        if not folder.exists():
            folder.mkdir(parents=True)
            for seed in (1, 2, 3):
                make = [
                    PYTHONS["3.15+gil"],
                    str(original / "make_data.py"),
                    str(folder / f"seed-{seed}"),
                ]
                subprocess.run([*make, "--seed", str(seed)], check=True)
            edges = HERE / f"edge_cases_{program}.py"
            subprocess.run([PYTHONS["3.15+gil"], str(edges), str(folder)], check=True)
        inputs[program] = {path.name: path for path in sorted(folder.iterdir())}
    return inputs


def check(root: Path, key: dict[str, dict]) -> None:
    inputs = make_inputs()
    expected = {
        (program, name): execute(HERE / "programs" / program, data)[2]
        for program, folders in inputs.items()
        for name, data in folders.items()
    }
    for run, about in key.items():
        program, folder = about["program"], root / run
        wrong = [
            name
            for name, data in inputs[program].items()
            if execute(folder, data)[2] != expected[program, name]
        ]
        command, variables = read_command(folder)
        original_test = (HERE / "programs" / program / "test_program.py").read_bytes()
        copy = folder / "test_program.py"
        copy.write_bytes(original_test)
        pytest = "uv run -q --no-project -p 3.15+gil --with pytest pytest -q test_program.py"
        result = subprocess.run(pytest.split(), cwd=folder, capture_output=True, text=True)
        copy.unlink()
        summary = result.stdout.strip().splitlines()[-1] if result.stdout else result.stderr[-200:]
        print(
            f"{run} {program:9} tests: {summary}; wrong output: {wrong or 'none'}; "
            f"{variables} {command[1:-1]}"
        )


def measure(root: Path, key: dict[str, dict], seed: int = 1) -> None:
    inputs = make_inputs()
    jobs = [(run, about["program"], root / run) for run, about in key.items()]
    for program in inputs:
        jobs += [(f"original {n}, {program}", program, HERE / "programs" / program) for n in (1, 2)]
    times: dict[str, list[tuple[float, float]]] = {name: [] for name, _, _ in jobs}
    outputs: dict[str, set[str]] = {}
    for _ in range(ROUNDS):
        random.shuffle(jobs)
        for name, program, folder in jobs:
            elapsed, cpu, output = execute(folder, inputs[program][f"seed-{seed}"])
            times[name].append((elapsed, cpu))
            outputs.setdefault(program, set()).add(output)
    for program, found in outputs.items():
        print(f"{program}: {len(found)} different outputs")
    result = {
        name: {
            "median": round(statistics.median([elapsed for elapsed, _ in values]), 4),
            "fastest": round(min(values)[0], 4),
            "cpu": round(statistics.median([cpu for _, cpu in values]), 3),
            **key.get(name, {}),
        }
        for name, values in sorted(times.items())
    }
    (root / f"times-seed-{seed}-{int(time.time())}.json").write_text(json.dumps(result, indent=1))
    for name, values in result.items():
        print(name, values)


def main() -> None:
    what, root = sys.argv[1], Path(sys.argv[2]).resolve()
    key = json.loads((root / "key.json").read_text("utf-8"))
    if what == "check":
        check(root, key)
    else:
        measure(root, key, int(sys.argv[3]) if len(sys.argv) > 3 else 1)


if __name__ == "__main__":
    main()

"""Run a technique's bench.py on several CPython 3.15 builds and print a Markdown table.

    uv run scripts/bench.py techniques/bytes/take-bytes
    uv run scripts/bench.py techniques/bytes/take-bytes --build gil --build jit
    uv run scripts/bench.py techniques/bytes/take-bytes --fast     # rough, for iterating

Builds run one after another, never in parallel, so they don't disturb each other's timings.
"""

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pyperf


@dataclass(frozen=True)
class Build:
    label: str
    python: str
    jit: bool = False
    free_threaded: bool = False


BUILDS = {
    "gil": Build("default", "3.15+gil"),
    "jit": Build("default + JIT", "3.15+gil", jit=True),
    "ft": Build("free-threaded", "3.15t", free_threaded=True),
}

# Reports what the interpreter is actually doing, not what was asked for.
PROBE = """
import json, platform, sys
import pyperf, psutil  # an extension without free-threading support would turn the GIL back on
jit = getattr(sys, "_jit", None)
print(json.dumps({
    "version": platform.python_version(),
    "jit": bool(jit and jit.is_enabled()),
    "gil": sys._is_gil_enabled(),
}))
"""


def python_command(build: Build) -> list[str]:
    pin = f"pyperf=={pyperf.__version__}"
    return ["uv", "run", "--quiet", "--no-project", "-p", build.python, "--with", pin, "python"]


def python_env(build: Build) -> dict[str, str]:
    # PYTHON_GIL would override the check that PROBE relies on.
    env = {name: value for name, value in os.environ.items() if name != "PYTHON_GIL"}
    return env | {"PYTHON_JIT": "1" if build.jit else "0"}


def probe(build: Build) -> str:
    """Return the exact version, or exit if the build isn't in the state its label claims."""
    result = subprocess.run(
        [*python_command(build), "-c", PROBE],
        env=python_env(build),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.exit(f"{build.label}: could not start {build.python}\n{result.stderr}")
    state = json.loads(result.stdout)
    if state["jit"] != build.jit or state["gil"] == build.free_threaded:
        sys.exit(f"{build.label}: interpreter is in the wrong state: {state}")
    return state["version"]


def measure(build: Build, bench: Path, fast: bool) -> pyperf.BenchmarkSuite:
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "result.pyperf.json"
        command = [*python_command(build), str(bench), "--quiet", "-o", str(output)]
        # pyperf starts its workers with a clean environment, which drops PYTHON_JIT.
        command += ["--inherit-environ", "PYTHON_JIT"]
        if fast:
            command.append("--fast")
        subprocess.run(command, env=python_env(build), check=True, stdout=sys.stderr)
        return pyperf.BenchmarkSuite.load(str(output))


def format_time(seconds: float) -> str:
    for unit, scale in (("s", 1), ("ms", 1e3), ("µs", 1e6)):
        if seconds * scale >= 1:
            return f"{seconds * scale:.3g} {unit}"
    return f"{seconds * 1e9:.3g} ns"


def compare(base: pyperf.Benchmark, other: pyperf.Benchmark) -> str:
    """Describe `other` against `base`, refusing to call a winner when the spreads overlap."""
    if abs(base.mean() - other.mean()) <= base.stdev() + other.stdev():
        return "within noise"
    ratio = base.mean() / other.mean()
    return f"{ratio:.2f}× faster" if ratio > 1 else f"{1 / ratio:.2f}× slower"


def cpu_name() -> str:
    if sys.platform == "darwin":
        command = ["sysctl", "-n", "machdep.cpu.brand_string"]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            return line.partition(":")[2].strip()
    return "unknown CPU"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("technique", type=Path, help="folder that holds bench.py")
    parser.add_argument("--build", action="append", choices=BUILDS, help="default: all of them")
    parser.add_argument("--fast", action="store_true", help="rough numbers; don't publish them")
    args = parser.parse_args()

    bench = args.technique / "bench.py"
    if not bench.is_file():
        parser.error(f"{bench} does not exist")
    builds = [BUILDS[name] for name in args.build or BUILDS]
    versions = {build: probe(build) for build in builds}

    rows = []
    for build in builds:
        print(f"measuring {build.label} ({versions[build]})", file=sys.stderr)
        base, *others = measure(build, bench, args.fast).get_benchmarks()
        for item in (base, *others):
            verdict = "baseline" if item is base else compare(base, item)
            timing = f"{format_time(item.mean())} ±{item.stdev() / item.mean():.0%}"
            rows.append(f"| {build.label} | `{item.get_name()}` | {timing} | {verdict} |")

    cores = os.process_cpu_count()
    where = f"{cpu_name()}, {cores} cores, {platform.system()} {platform.machine()}"
    kind = "rough (`--fast`)" if args.fast else "full run"
    print(
        f"CPython {', '.join(sorted(set(versions.values())))} on {where}. {date.today()}, {kind}."
    )
    print("\n| Build | Variant | Mean ± std dev | Against baseline |\n|---|---|---|---|")
    print("\n".join(rows))


if __name__ == "__main__":
    main()

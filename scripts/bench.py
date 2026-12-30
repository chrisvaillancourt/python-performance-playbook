"""Run a technique's bench.py on several CPython 3.15 builds and print a Markdown table.

    uv run scripts/bench.py techniques/bytes/take-bytes
    uv run scripts/bench.py techniques/bytes/take-bytes --build gil --build jit
    uv run scripts/bench.py techniques/bytes/take-bytes --fast     # rough, for iterating

Builds run one after another, never in parallel, so they don't disturb each other's timings.

A bench.py defines VARIANTS, or CASES to repeat the comparison for several inputs. It may also set:

    BUILDS = ["py314", "gil"]    measure these builds, and compare each variant with itself on the
                                 first one instead of with the first variant
    MEASURE_MEMORY = True        add a table of the peak memory each variant allocates
    GIL_ONLY = ["orjson>=3.13"]  packages without a free-threaded wheel. They are left out of that
                                 build, and bench.py leaves out the variants that need them

Packages it needs go in inline script metadata (PEP 723) at the top of the file.
"""

import argparse
import json
import os
import platform
import runpy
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
    "py314": Build("3.14", "3.14+gil"),
}
DEFAULT_BUILDS = ["gil", "jit", "ft"]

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

# Runs each variant once to fill caches, then again with tracemalloc on. The collection in between
# empties the free lists, which would otherwise hand out memory that tracemalloc doesn't see.
PEAK_MEMORY = """
import gc, json, runpy, sys, tracemalloc
bench = runpy.run_path(sys.argv[1])
peaks = []
for variants in bench["CASES"].values() if "CASES" in bench else [bench["VARIANTS"]]:
    for func in variants.values():
        func()
        gc.collect()
        tracemalloc.start()
        func()
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
print(json.dumps(peaks))
"""


def python_command(build: Build, bench: Path) -> list[str]:
    command = ["uv", "run", "--quiet", "--no-project", "-p", build.python]
    command += ["--with", f"pyperf=={pyperf.__version__}"]
    if not build.free_threaded:
        for package in runpy.run_path(str(bench)).get("GIL_ONLY", []):
            command += ["--with", package]
    if "# /// script" in bench.read_text():
        command += ["--with-requirements", str(bench)]
    return [*command, "python"]


def python_env(build: Build) -> dict[str, str]:
    # PYTHON_GIL would override the check that PROBE relies on.
    env = {name: value for name, value in os.environ.items() if name != "PYTHON_GIL"}
    return env | {"PYTHON_JIT": "1" if build.jit else "0"}


def probe(build: Build, bench: Path) -> str:
    """Return the exact version, or exit if the build isn't in the state its label claims."""
    result = subprocess.run(
        [*python_command(build, bench), "-c", PROBE],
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


def measure(build: Build, bench: Path, options: list[str]) -> list[pyperf.Benchmark]:
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "result.pyperf.json"
        command = [*python_command(build, bench), str(bench), "--quiet", "-o", str(output)]
        # pyperf starts its workers with a clean environment, which drops PYTHON_JIT.
        command += ["--inherit-environ", "PYTHON_JIT"]
        subprocess.run([*command, *options], env=python_env(build), check=True, stdout=sys.stderr)
        return pyperf.BenchmarkSuite.load(str(output)).get_benchmarks()


def measure_memory(build: Build, bench: Path) -> list[int]:
    command = [*python_command(build, bench), "-c", PEAK_MEMORY, str(bench)]
    result = subprocess.run(command, env=python_env(build), check=True, stdout=subprocess.PIPE)
    return json.loads(result.stdout)


def format_time(seconds: float) -> str:
    for unit, scale in (("s", 1), ("ms", 1e3), ("µs", 1e6)):
        if seconds * scale >= 1:
            return f"{seconds * scale:.3g} {unit}"
    return f"{seconds * 1e9:.3g} ns"


def format_size(size: int) -> str:
    for unit, scale in (("MiB", 2**20), ("KiB", 2**10)):
        if size >= scale:
            return f"{size / scale:.3g} {unit}"
    return f"{size} B"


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


def labels(item: pyperf.Benchmark) -> tuple[str, str]:
    """Return the case, empty when there is only one, and the variant."""
    metadata = item.get_metadata()
    return metadata.get("case", ""), metadata.get("variant", item.get_name())


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = [f"| {' | '.join(line)} |" for line in (header, *rows)]
    lines.insert(1, "|---" * len(header) + "|")
    return "\n".join(lines)


def build_rows(results: dict[Build, list[pyperf.Benchmark]]) -> list[list[str]]:
    """One row for each build and variant. The first variant is the baseline."""
    rows = []
    for build, items in results.items():
        for item in items:
            verdict = "baseline" if item is items[0] else compare(items[0], item)
            timing = f"{format_time(item.mean())} ±{item.stdev() / item.mean():.0%}"
            rows.append([build.label, f"`{item.get_name()}`", timing, verdict])
    return rows


def case_rows(results: dict[Build, list[pyperf.Benchmark]], across: bool) -> list[list[str]]:
    """One row for each case and variant, with a column for each build.

    The baseline is the first variant of the case or, with `across`, the same variant on the
    first build.
    """
    baselines: dict[tuple[Build, str], pyperf.Benchmark] = {}
    rows = []
    for first in next(iter(results.values())):
        case, variant = labels(first)
        cells = []
        for build, items in results.items():
            item = next((item for item in items if item.get_name() == first.get_name()), None)
            if item is None:
                cells.append("not available")
                continue
            base = first if across else baselines.setdefault((build, case), item)
            verdict = "baseline" if item is base else compare(base, item)
            cells.append(f"{format_time(item.mean())} ±{item.stdev() / item.mean():.0%}, {verdict}")
        rows.append([*([case] if case else []), f"`{variant}`", *cells])
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("technique", type=Path, help="folder that holds bench.py")
    parser.add_argument("--build", action="append", choices=BUILDS, help="default: what it needs")
    effort = parser.add_mutually_exclusive_group()
    effort.add_argument("--fast", action="store_true", help="rough numbers; don't publish them")
    effort.add_argument(
        "--min-time",
        type=float,
        help="shortest timing in seconds (default: 0.1); 0.05 halves a run",
    )
    args = parser.parse_args()

    bench = args.technique / "bench.py"
    if not bench.is_file():
        parser.error(f"{bench} does not exist")
    settings = runpy.run_path(str(bench))
    across = "BUILDS" in settings
    names = args.build or settings.get("BUILDS", DEFAULT_BUILDS)
    builds = [BUILDS[name] for name in names]
    versions = {build: probe(build, bench) for build in builds}

    if args.fast:
        options, kind = ["--fast"], "rough (`--fast`)"
    elif args.min_time:
        options = [f"--min-time={args.min_time}"]
        kind = f"full run, {args.min_time * 1000:.0f} ms timings"
    else:
        options, kind = [], "full run"

    results = {}
    for build in builds:
        print(f"measuring {build.label} ({versions[build]})", file=sys.stderr)
        results[build] = measure(build, bench, options)

    cores = os.process_cpu_count()
    where = f"{cpu_name()}, {cores} cores, {platform.system()} {platform.machine()}"
    print(
        f"CPython {', '.join(sorted(set(versions.values())))} on {where}. {date.today()}, {kind}.\n"
    )
    build_labels = [build.label for build in builds]
    names = [labels(item) for item in results[builds[0]]]
    lead = ["Case", "Variant"] if names[0][0] else ["Variant"]
    if across or names[0][0]:
        print(table([*lead, *build_labels], case_rows(results, across)))
    else:
        print(
            table(
                ["Build", "Variant", "Mean ± std dev", "Against baseline"],
                build_rows(results),
            )
        )

    if settings.get("MEASURE_MEMORY"):
        peaks = zip(*(measure_memory(build, bench) for build in builds), strict=True)
        rows = [
            [*([case] if case else []), f"`{variant}`", *map(format_size, sizes)]
            for (case, variant), sizes in zip(names, peaks, strict=True)
        ]
        print("\nPeak memory allocated by one call, from `tracemalloc`:\n")
        print(table([*lead, *build_labels], rows))


if __name__ == "__main__":
    main()

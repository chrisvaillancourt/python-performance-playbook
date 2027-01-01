"""Run a technique's bench.py on several CPython 3.15 builds and print a Markdown table.

    uv run scripts/bench.py techniques/bytes/take-bytes
    uv run scripts/bench.py techniques/bytes/take-bytes --build gil --build jit
    uv run scripts/bench.py techniques/bytes/take-bytes --fast     # rough, for iterating
    uv run scripts/bench.py techniques/io/* --min-time 0.05 --processes 10 --write --skip-done
    uv run scripts/bench.py techniques/bytes/take-bytes --history  # the ratios of all runs so far

Builds and techniques run one after another, never in parallel, so they don't disturb each other's
timings. A second bench.py waits until the first one has finished.

Every full run is added to runs/<topic>/<name>.jsonl, with its report and one time for each process
that pyperf started. So a later run can be compared with it, and `--write --skip-done` can publish
it without measuring again. A change to any code in the folder starts a new history.

The timings are worthless while other programs use the machine. The script looks for that before it
starts, and --wait-for-calm lets it wait. It can't see the other virtual machines on a shared
server. So look at the line above the table, which says how many timings vary by more than 10%.

A bench.py defines VARIANTS, or CASES to repeat the comparison for several inputs. It may also set:

    BUILDS = ["py314", "gil"]    measure these builds, and compare each variant with itself on the
                                 first one instead of with the first variant
    MEASURE_MEMORY = True        add a table of the peak memory each variant allocates. A list of
                                 cases in place of True limits the table to them
    GIL_ONLY = ["orjson>=3.13"]  packages without a free-threaded wheel. They are left out of that
                                 build, and bench.py leaves out the variants that need them
    GIL_RETURNS = True           an extension turns the GIL back on, and the note says so. Without
                                 this, such a benchmark is refused on the free-threaded build

Packages it needs go in inline script metadata (PEP 723) at the top of the file.
"""

import argparse
import fcntl
import hashlib
import json
import os
import platform
import runpy
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import psutil
import pyperf

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
NOISY = 0.10  # A timing that varies by more than this is called noisy.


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

# Reports what the interpreter is actually doing, not what was asked for. It runs the benchmark
# once, because an extension without free-threading support turns the GIL back on when it loads.
PROBE = """
import json, os, platform, sys
import pyperf, psutil
sys.path.insert(0, os.path.dirname(sys.argv[1]))
import bench  # Not with runpy, because pickle has to find its functions and classes.
bench = vars(bench)
if not sys._is_gil_enabled():
    for variants in bench["CASES"].values() if "CASES" in bench else [bench["VARIANTS"]]:
        for func in variants.values():
            func()
jit = getattr(sys, "_jit", None)
print(json.dumps({
    "version": platform.python_version(),
    "jit": bool(jit and jit.is_enabled()),
    "gil": sys._is_gil_enabled(),
    "gil_returns": bench.get("GIL_RETURNS", False),
}))
"""

# Runs each variant once to fill caches, then again with tracemalloc on. The collection in between
# empties the free lists, which would otherwise hand out memory that tracemalloc doesn't see.
PEAK_MEMORY = """
import gc, json, os, sys, tracemalloc
sys.path.insert(0, os.path.dirname(sys.argv[1]))
import bench
bench = vars(bench)
peaks = []
for case, variants in bench.get("CASES", {"": bench.get("VARIANTS")}).items():
    if bench["MEASURE_MEMORY"] is not True and case not in bench["MEASURE_MEMORY"]:
        continue
    for variant, func in variants.items():
        func()
        gc.collect()
        tracemalloc.start()
        func()
        peaks.append([case, variant, tracemalloc.get_traced_memory()[1]])
        tracemalloc.stop()
print(json.dumps(peaks))
"""


# A loop that always does the same work, so that its time shows how busy the machine is.
FIXED_LOOP = """
import time
times = []
for _ in range(10):
    start = time.perf_counter()
    for i in range(200_000):
        pass
    times.append(time.perf_counter() - start)
print(*times)
"""
MEMORY_TITLE = "Peak memory allocated by one call, from `tracemalloc`:"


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


def probe(build: Build, bench: Path) -> tuple[str, str]:
    """Return the version and a remark, or exit if the build isn't what its label claims."""
    result = subprocess.run(
        [*python_command(build, bench), "-c", PROBE, str(bench)],
        env=python_env(build),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.exit(f"{build.label}: could not start {build.python}\n{result.stderr}")
    state = json.loads(result.stdout.splitlines()[-1])
    gil_returned = build.free_threaded and state["gil"]
    if state["jit"] != build.jit or (gil_returned and not state["gil_returns"]):
        sys.exit(f"{build.label}: interpreter is in the wrong state: {state}")
    remark = "In some free-threaded rows, an extension turned the GIL back on."
    return state["version"], remark if gil_returned else ""


def measure(build: Build, bench: Path, options: list[str]) -> list[pyperf.Benchmark]:
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "result.pyperf.json"
        command = [*python_command(build, bench), str(bench), "--quiet", "-o", str(output)]
        # pyperf starts its workers with a clean environment, which drops PYTHON_JIT.
        command += ["--inherit-environ", "PYTHON_JIT"]
        subprocess.run([*command, *options], env=python_env(build), check=True, stdout=sys.stderr)
        return pyperf.BenchmarkSuite.load(str(output)).get_benchmarks()


def measure_memory(build: Build, bench: Path) -> dict[tuple[str, str], int]:
    command = [*python_command(build, bench), "-c", PEAK_MEMORY, str(bench)]
    result = subprocess.run(command, env=python_env(build), check=True, stdout=subprocess.PIPE)
    peaks = json.loads(result.stdout.splitlines()[-1])
    return {(case, variant): size for case, variant, size in peaks}


def three_digits(value: float) -> str:
    """Write 9.996 as 10 and 1010 as 1010, where `:.3g` alone would say 1.01e+03."""
    return f"{value:.0f}" if value >= 999.5 else f"{value:.3g}"


def format_time(seconds: float) -> str:
    for unit, scale in (("s", 1), ("ms", 1e3), ("µs", 1e6)):
        if seconds * scale >= 0.9995:
            return f"{three_digits(seconds * scale)} {unit}"
    return f"{three_digits(seconds * 1e9)} ns"


def format_size(size: int) -> str:
    for unit, scale in (("MiB", 2**20), ("KiB", 2**10)):
        if size >= scale:
            return f"{three_digits(size / scale)} {unit}"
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
    """Write a Markdown table. A `|` inside a cell would end it, even in backticks."""
    escaped = [[cell.replace("|", "\\|") for cell in line] for line in (header, *rows)]
    lines = [f"| {' | '.join(line)} |" for line in escaped]
    lines.insert(1, "|---" * len(header) + "|")
    return "\n".join(lines)


def build_rows(results: dict[Build, list[pyperf.Benchmark]]) -> list[list[str]]:
    """One row for each build and variant. The first variant is the baseline."""
    rows = []
    for build, items in results.items():
        for item in items:
            verdict = "baseline" if item is items[0] else compare(items[0], item)
            timing = f"{format_time(item.mean())} ±{spread(item):.0%}"
            rows.append([build.label, f"`{item.get_name()}`", timing, verdict])
    return rows


def all_variants(results: dict[Build, list[pyperf.Benchmark]]) -> list[tuple[str, str, str]]:
    """Return name, case and variant of each benchmark, also of those that some builds lack."""
    longest = max(results.values(), key=len)
    names = {item.get_name(): labels(item) for item in longest}
    for items in results.values():
        for item in items:
            names.setdefault(item.get_name(), labels(item))
    return [(name, case, variant) for name, (case, variant) in names.items()]


def case_rows(results: dict[Build, list[pyperf.Benchmark]], across: bool) -> list[list[str]]:
    """One row for each case and variant, with a column for each build.

    The baseline is the first variant of the case or, with `across`, the same variant on the
    first build.
    """
    baselines: dict[tuple[Build, str], pyperf.Benchmark] = {}
    rows = []
    for name, case, variant in all_variants(results):
        cells, first = [], None
        for build, items in results.items():
            item = next((item for item in items if item.get_name() == name), None)
            if item is None:
                cells.append("not available")
                continue
            first = first or item
            base = first if across else baselines.setdefault((build, case), item)
            verdict = "baseline" if item is base else compare(base, item)
            cells.append(f"{format_time(item.mean())} ±{spread(item):.0%}, {verdict}")
        rows.append([*([case] if case else []), f"`{variant}`", *cells])
    return rows


def machine_noise(processes: int = 8) -> float:
    """Return how much slower a slow round of a fixed loop is than the fastest one.

    One round in ten may be slower still, because every machine has a hiccup now and then.
    """
    times: list[float] = []
    for _ in range(processes):
        command = [sys.executable, "-c", FIXED_LOOP]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        times += map(float, result.stdout.split())
    return sorted(times)[len(times) * 9 // 10] / min(times) - 1


def busy_cores() -> float:
    """Return how many cores other programs use, measured over two seconds."""
    return psutil.cpu_percent(2) / 100 * psutil.cpu_count()


def check_machine(wait_minutes: float) -> float:
    """Warn if the machine is busy, after waiting up to some minutes for a calm moment."""
    end = time.monotonic() + wait_minutes * 60
    while (busy := busy_cores()) > 0.5 and time.monotonic() < end:
        print(f"other programs use {busy:.1f} cores, waiting", file=sys.stderr)
        time.sleep(20)
    if busy > 0.5:
        print(f"warning: other programs use {busy:.1f} cores", file=sys.stderr)
    return machine_noise()


@contextmanager
def only_one() -> Generator[None]:
    """Let other runs of this script wait, because two benchmarks at once spoil each other."""
    with open(Path(tempfile.gettempdir()) / "playbook-bench.lock", "w") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("waiting for another benchmark to finish", file=sys.stderr)
            fcntl.flock(file, fcntl.LOCK_EX)
        yield


def name_of(technique: Path) -> str:
    return "/".join(technique.resolve().parts[-2:])


def fingerprint(bench: Path) -> str:
    """Return a hash of the code in the folder, because some benchmarks use other files there."""
    files = [file for file in bench.parent.iterdir() if file.suffix in (".py", ".pyx", ".c")]
    return hashlib.sha256(b"".join([file.read_bytes() for file in sorted(files)])).hexdigest()[:12]


def process_times(item: pyperf.Benchmark) -> list[float]:
    """Return the mean time of each process, with four digits."""
    runs = [run.values for run in item.get_runs() if run.values]
    return [float(f"{statistics.fmean(values):.4g}") for values in runs]


def save_run(
    technique: Path,
    kind: str,
    noise: float,
    versions: dict[Build, str],
    results: dict[Build, list[pyperf.Benchmark]],
    report: str,
) -> None:
    rows = []
    for build, items in results.items():
        for item in items:
            case, variant = labels(item)
            row = {"build": build.label, "python": versions[build], "case": case}
            rows.append(row | {"variant": variant, "times": process_times(item)})
    run = {
        "finished": f"{datetime.now(UTC):%Y-%m-%dT%H:%MZ}",
        "kind": kind,
        "machine": machine(),
        "noise": round(noise, 2),
        "bench": fingerprint(technique / "bench.py"),
        "rows": rows,
        "report": report,
    }
    file = RUNS / f"{name_of(technique)}.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "a", encoding="utf-8") as lines:
        lines.write(json.dumps(run, ensure_ascii=False) + "\n")


def load_runs(technique: Path) -> list[dict]:
    """Return the runs of a benchmark as it is now. Changing bench.py starts a new history."""
    file = RUNS / f"{name_of(technique)}.jsonl"
    if not file.exists():
        return []
    runs = [json.loads(line) for line in file.read_text("utf-8").splitlines()]
    return [run for run in runs if run["bench"] == fingerprint(technique / "bench.py")]


def history(technique: Path, across: bool) -> str:
    """Show the ratio of each variant to its baseline in every run, the oldest first."""
    runs = load_runs(technique)
    ratios: dict[tuple[str, str, str], list[str]] = {}
    for number, run in enumerate(runs):
        baselines: dict[tuple[str, str], float] = {}
        for row in run["rows"]:
            mean = statistics.fmean(row["times"])
            key = (row["case"], row["variant"] if across else row["build"])
            if key in baselines:
                ratio = baselines[key] / mean
                cell = f"{ratio:.2f}× faster" if ratio > 1 else f"{1 / ratio:.2f}× slower"
            else:
                baselines[key], cell = mean, "baseline"
            cells = ratios.setdefault((row["case"], row["variant"], row["build"]), [])
            cells += ["–"] * (number - len(cells)) + [cell]
    rows = [
        [case, f"`{variant}`", build, *cells, *["–"] * (len(runs) - len(cells))]
        for (case, variant, build), cells in ratios.items()
    ]
    title = "\n".join(
        [
            f"{i}. {run['finished']}, {run['kind']}, CPython "
            f"{', '.join(sorted({row['python'] for row in run['rows']}))} on {run['machine']}"
            for i, run in enumerate(runs, 1)
        ]
    )
    header = ["Case", "Variant", "Build", *[str(i) for i in range(1, len(runs) + 1)]]
    return f"{title or 'No runs of this benchmark yet'}\n\n{table(header, rows)}"


def old_block(note: str) -> tuple[int, int] | None:
    """Return the lines of the earlier output under `## Results`.

    If there are tables from several machines, take the one from this machine or, in the cloud,
    where the processor changes from day to day, from the same system.
    """
    lines = note.split("\n")
    if "## Results" not in lines:
        raise ValueError("the note has no heading `## Results`")
    top = lines.index("## Results") + 1
    bottom = next((i for i in range(top, len(lines)) if lines[i].startswith("## ")), len(lines))
    starts = [i for i in range(top, bottom) if lines[i].startswith("CPython 3.")]
    same = [i for i in starts if f" on {machine()}." in lines[i]]
    same = same or [i for i in starts if f", {platform.system()} {platform.machine()}." in lines[i]]
    if not starts:
        return None
    if len(same) != 1 and len(starts) > 1:
        raise ValueError("the note has several tables, and it isn't clear which one to replace")
    start = end = (same or starts)[0]
    for i in range(start + 1, bottom):
        if lines[i].startswith("|"):
            end = i
        elif lines[i] not in ("", MEMORY_TITLE):
            break
    if end == start:
        raise ValueError("there is text between the line about the machine and its table")
    return start, end + 1


def builds_in(text: str) -> list[str]:
    """Return the names of the builds that a table has a column or rows for."""
    return [name for name, build in BUILDS.items() if f"| {build.label} |" in text]


def put_into_note(note: str, report: str) -> str:
    """Replace the output of an earlier run under `## Results`, and keep the text around it."""
    lines = note.split("\n")
    if block := old_block(note):
        lines[slice(*block)] = [report.strip()]
    else:
        lines.insert(lines.index("## Results") + 1, f"\n{report.strip()}")
    return "\n".join(lines)


def machine() -> str:
    cores = os.process_cpu_count()
    return f"{cpu_name()}, {cores} cores, {platform.system()} {platform.machine()}"


def spread(item: pyperf.Benchmark) -> float:
    return item.stdev() / item.mean()


def describe(
    settings: dict,
    kind: str,
    versions: dict[Build, str],
    remarks: list[str],
    results: dict[Build, list[pyperf.Benchmark]],
) -> str:
    """Return the line about the machine and the tables, ready to paste into the note."""
    across = "BUILDS" in settings
    items = [item for items in results.values() for item in items]
    noisy = sum([spread(item) > NOISY for item in items])
    python = ", ".join(sorted(set(versions.values())))
    intro = f"CPython {python} on {machine()}. {date.today()}, {kind}."
    verb = "varies" if noisy == 1 else "vary"
    intro += f" {noisy} of {len(items)} timings {verb} by more than {NOISY:.0%}."
    intro = " ".join([intro, *remarks])
    build_labels = [build.label for build in results]
    has_cases = bool(labels(items[0])[0])
    lead = ["Case", "Variant"] if has_cases else ["Variant"]
    if across or has_cases:
        timings = table([*lead, *build_labels], case_rows(results, across))
    else:
        header = ["Build", "Variant", "Mean ± std dev", "Against baseline"]
        timings = table(header, build_rows(results))
    return f"{intro}\n\n{timings}"


def describe_memory(
    bench: Path, builds: list[Build], results: dict[Build, list[pyperf.Benchmark]]
) -> str:
    peaks = [measure_memory(build, bench) for build in builds]
    rows = []
    for _, case, variant in all_variants(results):
        sizes = [peak.get((case, variant)) for peak in peaks]
        if not any(sizes):
            continue  # MEASURE_MEMORY names other cases.
        cells = ["not available" if size is None else format_size(size) for size in sizes]
        rows.append([*([case] if case else []), f"`{variant}`", *cells])
    lead = ["Case", "Variant"] if rows[0][0][0] != "`" else ["Variant"]
    return f"{MEMORY_TITLE}\n\n{table([*lead, *[build.label for build in builds]], rows)}"


def run_technique(technique: Path, args: argparse.Namespace) -> None:
    bench = technique / "bench.py"
    settings = runpy.run_path(str(bench))
    names = args.build or settings.get("BUILDS", DEFAULT_BUILDS)
    builds = [BUILDS[name] for name in names]
    options, kind = [], "full run"
    if args.fast:
        options, kind = ["--fast"], "rough (`--fast`)"
    if args.min_time:
        options.append(f"--min-time={args.min_time}")
        kind += f", {args.min_time * 1000:.0f} ms timings"
    if args.processes:
        options.append(f"--processes={args.processes}")
        kind += f", {args.processes} processes"

    note = technique / "README.md"
    if args.write and (block := old_block(note.read_text("utf-8"))):
        old = builds_in("\n".join(note.read_text("utf-8").split("\n")[slice(*block)]))
        if set(old) != set(names):
            sys.exit(f"the table in the note is for {' '.join(f'--build {name}' for name in old)}")

    if args.skip_done:
        labels_and_versions = {(build.label, probe(build, bench)[0]) for build in builds}
        for run in reversed(load_runs(technique)):
            rows = {(row["build"], row["python"]) for row in run["rows"]}
            if (run["kind"], run["machine"], rows) == (kind, machine(), labels_and_versions):
                print(f"{name_of(technique)}: done on {run['finished']}", file=sys.stderr)
                if args.write:
                    note.write_text(put_into_note(note.read_text("utf-8"), run["report"]), "utf-8")
                return

    noise = check_machine(args.wait_for_calm)
    states = {build: probe(build, bench) for build in builds}
    versions = {build: version for build, (version, _) in states.items()}
    remarks = [remark for _, remark in states.values() if remark]
    results = {}
    for build in builds:
        print(f"{name_of(technique)}: {build.label} ({versions[build]})", file=sys.stderr)
        results[build] = measure(build, bench, options)

    report = describe(settings, kind, versions, remarks, results)
    if settings.get("MEASURE_MEMORY"):
        report += "\n\n" + describe_memory(bench, builds, results)
    print(report)
    if not args.fast:
        save_run(technique, kind, noise, versions, results, report)
    if args.write:
        note.write_text(put_into_note(note.read_text("utf-8"), report), "utf-8")
        print(f"wrote the table into {note}. Now check the numbers in the text", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("techniques", type=Path, nargs="+", help="folders that hold a bench.py")
    parser.add_argument("--build", action="append", choices=BUILDS, help="default: what it needs")
    effort = parser.add_mutually_exclusive_group()
    effort.add_argument("--fast", action="store_true", help="rough numbers; don't publish them")
    effort.add_argument(
        "--min-time",
        type=float,
        help="shortest timing in seconds (default: 0.1); 0.05 halves a run",
    )
    parser.add_argument(
        "--processes",
        type=int,
        help="fresh processes for each variant (default: 20, or what bench.py says). "
        "10 is enough for a long batch",
    )
    parser.add_argument("--write", action="store_true", help="put the table into the README.md")
    parser.add_argument(
        "--skip-done",
        action="store_true",
        help="skip a technique if runs/ has such a run of the same bench.py",
    )
    parser.add_argument(
        "--wait-for-calm",
        type=float,
        default=0,
        metavar="MINUTES",
        help="wait up to this long before each technique if the machine is busy",
    )
    parser.add_argument("--history", action="store_true", help="only show the runs so far")
    args = parser.parse_args()
    for technique in args.techniques:
        if not (technique / "bench.py").is_file():
            parser.error(f"{technique / 'bench.py'} does not exist")
    if args.write and args.fast:
        parser.error("don't publish rough numbers: leave out --fast or --write")
    if args.write and args.min_time and args.min_time < 0.05:
        parser.error("timings shorter than 0.05 seconds are too rough to publish")

    if args.history:
        for technique in args.techniques:
            settings = runpy.run_path(str(technique / "bench.py"))
            print(f"# {name_of(technique)}\n\n{history(technique, 'BUILDS' in settings)}\n")
        return

    failed = []
    with only_one():
        for technique in args.techniques:
            try:
                run_technique(technique, args)
            except (Exception, SystemExit) as error:
                # One broken benchmark shouldn't cost the rest of a long batch.
                print(f"{name_of(technique)} failed: {error!r}", file=sys.stderr)
                failed.append(name_of(technique))
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()

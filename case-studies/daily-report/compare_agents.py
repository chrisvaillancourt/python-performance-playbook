"""Find out which ideas make agents/without_guide.py faster than agents/with_guide.py.

Takes ideas out of the faster program, one at a time and then all together, and times the results.

    uv run --no-project -p 3.15+gil compare_agents.py [ROUNDS]

Every run is a fresh process. The versions take turns, so that a slow minute hits all of them.
"""

import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import make_data

AGENTS = Path(__file__).parent / "agents"
# What each idea looks like in without_guide.py, and the code that does without it.
IDEAS = {
    "blocks of 1 MB, not the whole part of the log at once": [
        ("BLOCK_SIZE = 1_000_000", "BLOCK_SIZE = 1_000_000_000")
    ],
    "skip unpaid orders before parsing them": [("""containing='"paid"')""", "containing='')")],
    "parse all orders in one call, not one for each line": [
        (
            """records = json.loads(f"[{','.join(lines)}]", parse_float=Decimal)""",
            "records = map(json.JSONDecoder(parse_float=Decimal).decode, lines)",
        )
    ],
    "skip ignored paths in the pattern": [
        ("""method=([A-Z]+ path={IGNORED}\\S+) \"""", """method=([A-Z]+ path=\\S+) \""""),
        (
            "rows = REQUEST.findall(block)",
            "ignored = tuple([f' path={path}' for path in IGNORED_PATHS])\n"
            "    rows = [row for row in REQUEST.findall(block) if not row[2].endswith(ignored)]",
        ),
        ("""REQUEST.pattern.replace(IGNORED, "")""", "REQUEST.pattern"),
    ],
    "three workers beside the main process, not four": [("WORKERS = 3 ", "WORKERS = 4 ")],
    "count sessions in the workers": [
        (
            "    summary.sessions = [find_sessions(summary.visit_times, summary.visitors)]\n",
            "",
        ),
        (
            "    count = 0\n    last_visits: dict[int, float] = {}\n    for part in log.sessions:",
            "    sessions = find_sessions(log.visit_times, log.visitors)\n"
            "    return len(sessions.users), sessions.count\n"
            "    count = 0\n    last_visits: dict[int, float] = {}\n    for part in log.sessions:",
        ),
    ],
    "plain processes with pipes, not a pool": [
        (
            "    results = []\n    for start, end in pairwise(edges):",
            "    from concurrent.futures import ProcessPoolExecutor\n\n"
            "    pool = ProcessPoolExecutor(WORKERS, context)\n"
            "    futures = [pool.submit(summarize_log, path, *ends) for ends in pairwise(edges)]\n"
            "    def finish_pool() -> LogSummary:\n"
            "        log = LogSummary()\n"
            "        for future in futures:\n"
            "            log.add(future.result())\n"
            "        pool.shutdown()\n"
            "        return log\n\n"
            "    return finish_pool\n"
            "    results = []\n    for start, end in pairwise(edges):",
        )
    ],
    "gc.freeze() before the exit": [("    gc.freeze()  # Python", "    # Python")],
}


def without(source: str, ideas: list[str]) -> str:
    for idea in ideas:
        for old, new in IDEAS[idea]:
            assert source.count(old) == 1, f"{old!r} isn't in the program exactly once"
            source = source.replace(old, new)
    return source


def run(program: Path, data: Path) -> tuple[float, float, bytes]:
    """Return the seconds on the clock, the CPU seconds of all processes, and the output."""
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    command = [sys.executable, str(program), str(data)]
    output = subprocess.run(command, stdout=subprocess.PIPE, check=True).stdout
    seconds = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    used = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    return seconds, used, output


def main(rounds: int = 11) -> None:
    fast = (AGENTS / "without_guide.py").read_text("utf-8")
    sources = {"without the guide": fast}
    sources |= {f"without: {idea}": without(fast, [idea]) for idea in IDEAS}
    sources["without all of these"] = without(fast, list(IDEAS))
    sources["with the guide"] = (AGENTS / "with_guide.py").read_text("utf-8")
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        make_data.main(folder / "data")
        programs = {}
        for i, (label, source) in enumerate(sources.items()):
            programs[label] = folder / f"{i}.py"
            programs[label].write_text(source, "utf-8")
        times: dict[str, list[tuple[float, float]]] = {label: [] for label in programs}
        expected = None
        for _ in range(rounds):
            for label, program in programs.items():
                seconds, used, output = run(program, folder / "data")
                expected = expected or output
                assert output == expected, f"{label} prints another report"
                times[label].append((seconds, used))
    print("| Program | Time | CPU time of all processes |\n|---|---|---|")
    for label, pairs in times.items():
        seconds, used = (statistics.median(part) for part in zip(*pairs, strict=True))
        print(f"| {label} | {seconds:.3f} s | {used:.2f} s |")


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))

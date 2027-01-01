"""Check the parts of scripts/ that change files or draw conclusions."""

import importlib.util
import json
import re
from pathlib import Path
from types import ModuleType

import pytest

pytest.importorskip("pyperf")
ROOT = Path(__file__).parent.parent
TABLE = "| Variant | default |\n|---|---|\n| `new` | 1 ms |"
REPORT = f"CPython 3.15.3 on a machine. 2027-01-01, full run.\n\n{TABLE}"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = load("bench")


def test_a_new_table_replaces_the_old_one_and_keeps_the_text() -> None:
    note = (
        "# Title\n\nSummary.\n\n## Results\n\n"
        "CPython 3.15.2 on a machine. 2026-12-30, full run.\n\n"
        "| Variant | default |\n|---|---|\n| `old` | 2 ms |\n\n"
        f"{bench.MEMORY_TITLE}\n\n| Variant | default |\n|---|---|\n| `old` | 2 KiB |\n\n"
        "The records have three fields.\n\n| Another | table |\n|---|---|\n\n## Sources\n"
    )
    assert bench.put_into_note(note, REPORT) == (
        f"# Title\n\nSummary.\n\n## Results\n\n{REPORT}\n\n"
        "The records have three fields.\n\n| Another | table |\n|---|---|\n\n## Sources\n"
    )


def test_a_first_table_goes_below_the_heading() -> None:
    note = "# Title\n\n## Results\n\nEach variant runs once.\n\n## Sources\n"
    expected = f"# Title\n\n## Results\n\n{REPORT}\n\nEach variant runs once.\n\n## Sources\n"
    assert bench.put_into_note(note, REPORT) == expected
    with pytest.raises(ValueError, match="no heading"):
        bench.put_into_note("# Title\n", REPORT)


def test_numbers_and_cells_are_readable() -> None:
    times = [bench.format_time(seconds) for seconds in (1.5, 0.9996, 0.0123, 9.996e-6, 9.999e-7)]
    assert times == ["1.5 s", "1 s", "12.3 ms", "10 µs", "1 µs"]
    assert [bench.format_size(size) for size in (512, 1010 * 1024)] == ["512 B", "1010 KiB"]
    assert bench.table(["Variant"], [["`a | b`"]]) == "| Variant |\n|---|\n| `a \\| b` |"


@pytest.mark.parametrize("note", sorted(ROOT.glob("techniques/*/*/README.md")), ids=str)
def test_every_note_can_take_a_new_table(note: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A new table replaces the one from the same machine, and every other line stays."""
    text = note.read_text("utf-8")
    results = text.partition("\n## Results\n")[2].partition("\n## ")[0]
    machines = re.findall(r"^CPython 3.+? on (.+?)\. 20", results, flags=re.M)
    assert machines, "the results begin with the line about the machine"
    for machine in machines:
        monkeypatch.setattr(bench, "machine", lambda machine=machine: machine)
        new = bench.put_into_note(text, "NEW REPORT")
        others = [other for other in machines if other != machine]
        assert [other for other in machines if other in new] == others
        start, end = bench.old_block(text)
        assert bench.put_into_note(text, "\n".join(text.split("\n")[start:end])) == text


def run_of(bench_file: Path, default: list[float], other: list[float]) -> str:
    row = {"build": "default", "python": "3.15.3", "case": ""}
    rows = [row | {"variant": "a", "times": default}, row | {"variant": "b", "times": other}]
    run = {"finished": "2027-01-01T00:00Z", "kind": "full run", "machine": "M", "rows": rows}
    return json.dumps(run | {"bench": bench.fingerprint(bench_file)})


def test_history_shows_the_ratio_of_every_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    technique = tmp_path / "topic" / "name"
    technique.mkdir(parents=True)
    (technique / "bench.py").write_text("VARIANTS = {}\n")
    monkeypatch.setattr(bench, "RUNS", tmp_path / "runs")
    file = tmp_path / "runs" / "topic" / "name.jsonl"
    file.parent.mkdir(parents=True)
    runs = [
        run_of(technique / "bench.py", [3.0, 3.0, 9.0], [1.5, 1.5]),
        run_of(technique / "bench.py", [3.0], [1.0]),
    ]
    file.write_text("\n".join(runs) + "\n")
    table = bench.history(technique, across=False)
    assert "|  | `b` | default | 3.33× faster | 3.00× faster |" in table
    (technique / "bench.py").write_text("VARIANTS = {}  # changed\n")
    assert "No runs" in bench.history(technique, across=False)

import importlib
import re
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parent.parent
TECHNIQUES = sorted(path for path in ROOT.glob("techniques/*/*") if path.is_dir())
HEADINGS = ["## Use it when", "## Don't use it when", "## Results", "## Sources"]

technique = pytest.mark.parametrize(
    "folder", TECHNIQUES, ids=[str(path.relative_to(ROOT / "techniques")) for path in TECHNIQUES]
)


def load(folder: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Import a bench.py by name, so that worker processes can import it too."""
    monkeypatch.syspath_prepend(folder)
    for name in ["bench", *(path.stem for path in folder.glob("*.py"))]:
        monkeypatch.delitem(sys.modules, name, raising=False)
    return importlib.import_module("bench")


@contextmanager
def skip_without_packages(folder: Path) -> Generator[None]:
    """The free-threaded run in CI installs pytest and nothing else."""
    try:
        yield
    except ModuleNotFoundError as error:
        if "# /// script" not in (folder / "bench.py").read_text():
            raise
        pytest.skip(f"{error.name} is not installed")


@technique
def test_variants_return_the_same_value(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with skip_without_packages(folder):
        compare_variants(load(folder, monkeypatch))


def compare_variants(bench: ModuleType) -> None:
    cases = bench.CASES if hasattr(bench, "CASES") else {"": bench.VARIANTS}
    for case, variants in cases.items():
        results = {name: func() for name, func in variants.items()}
        if hasattr(bench, "BUILDS"):
            continue  # Each variant is compared with itself on another build.
        assert len(results) >= 2
        baseline = next(iter(results))
        for name, result in results.items():
            assert result == results[baseline], f"{case} {name!r} differs from {baseline!r}"


@technique
def test_note_is_complete_and_indexed(folder: Path) -> None:
    note = (folder / "README.md").read_text()
    assert [heading for heading in HEADINGS if f"\n{heading}\n" not in note] == []
    assert "| Variant |" in note, "paste the output of scripts/bench.py under Results"
    assert "rough (`--fast`)" not in note, "publish a full run, not a --fast one"
    link = f"({folder.relative_to(ROOT)}/README.md)"
    assert link in (ROOT / "README.md").read_text()
    assert link in (ROOT / "GUIDE.md").read_text()


def test_every_row_of_a_table_has_the_same_number_of_cells() -> None:
    """A `|` inside a cell ends it, even in backticks. It has to be written as `\\|`."""
    broken = []
    pages = [*ROOT.glob("techniques/**/*.md"), *ROOT.glob("case-studies/**/*.md")]
    for page in [*ROOT.glob("*.md"), *pages]:
        columns = 0
        for number, line in enumerate(page.read_text("utf-8").splitlines(), 1):
            cells = len(re.findall(r"(?<!\\)\|", line)) if line.startswith("|") else 0
            columns = columns if cells and columns else cells
            if cells != columns:
                broken.append(f"{page.relative_to(ROOT)}:{number}")
    assert broken == []


def test_tables_are_made_from_the_notes() -> None:
    """If this fails, run `uv run scripts/guide.py`."""
    command = [sys.executable, ROOT / "scripts" / "guide.py", "--check"]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def without_code(text: str) -> str:
    """Remove code, in which `handlers[name](x)` looks like a link."""
    return re.sub(r"```.*?```|`[^`\n]*`", "code", text, flags=re.DOTALL)


def test_links_between_files_work() -> None:
    broken = [
        f"{page.relative_to(ROOT)}: {target}"
        for page in [
            *ROOT.glob("*.md"),
            *ROOT.glob("techniques/*/*/README.md"),
            *ROOT.glob("case-studies/*/README.md"),
        ]
        for target in re.findall(r"\]\(([^)#:\s]+)(?:#[^)]*)?\)", without_code(page.read_text()))
        if not (page.parent / target).exists()
    ]
    assert broken == []


def test_guide_repeats_only_numbers_from_the_linked_note() -> None:
    """Every ratio in a row of GUIDE.md must appear in the note that the row links to."""
    wrong = []
    for row in (ROOT / "GUIDE.md").read_text().splitlines():
        links = re.findall(r"\((techniques/[^)]+/README\.md)\)", row)
        if row.startswith("|") and links:
            notes = "".join((ROOT / link).read_text() for link in links)
            wrong += [
                f"{ratio} is not in {', '.join(links)}"
                for ratio in re.findall(r"[\d.,]+×", row)
                if ratio not in notes
            ]
    assert wrong == []

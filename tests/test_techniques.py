import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
TECHNIQUES = sorted(path for path in ROOT.glob("techniques/*/*") if path.is_dir())
HEADINGS = ["## Use it when", "## Don't use it when", "## Results", "## Sources"]

technique = pytest.mark.parametrize(
    "folder", TECHNIQUES, ids=[str(path.relative_to(ROOT / "techniques")) for path in TECHNIQUES]
)


@technique
def test_variants_return_the_same_value(folder: Path) -> None:
    spec = importlib.util.spec_from_file_location("bench", folder / "bench.py")
    assert spec and spec.loader
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)

    assert len(bench.VARIANTS) >= 2
    baseline, *others = bench.VARIANTS
    expected = bench.VARIANTS[baseline]()
    for name in others:
        assert bench.VARIANTS[name]() == expected, f"{name!r} differs from {baseline!r}"


@technique
def test_note_is_complete_and_indexed(folder: Path) -> None:
    note = (folder / "README.md").read_text()
    assert [heading for heading in HEADINGS if f"\n{heading}\n" not in note] == []
    assert "| Build | Variant |" in note, "paste the output of scripts/bench.py under Results"
    assert "rough (`--fast`)" not in note, "publish a full run, not a --fast one"
    assert f"({folder.relative_to(ROOT)}/README.md)" in (ROOT / "README.md").read_text()

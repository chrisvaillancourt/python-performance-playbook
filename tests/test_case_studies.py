"""Run the tests of the programs in case-studies/guide-test, which all have the same names."""

import subprocess
import sys
from pathlib import Path

import pytest

PROGRAMS = sorted((Path(__file__).parent.parent / "case-studies/guide-test/programs").iterdir())


@pytest.mark.parametrize("folder", PROGRAMS, ids=lambda folder: folder.name)
def test_program_passes_its_own_tests(folder: Path) -> None:
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_program.py"]
    result = subprocess.run(command, cwd=folder, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout

"""Insert 500 rows into an SQLite file on disk, in commits of 1, 10 or 100 rows."""

import atexit
import shutil
import sqlite3
import tempfile
from collections.abc import Callable
from functools import cache
from pathlib import Path

ROWS = 500
SYNCHRONOUS = {"OFF": 0, "NORMAL": 1, "FULL": 2}


@cache
def folder() -> Path:
    path = Path(tempfile.mkdtemp())
    atexit.register(shutil.rmtree, path)
    mount = max(
        (line.split() for line in Path("/proc/mounts").read_text().splitlines()),
        key=lambda fields: len(fields[1]) * path.is_relative_to(fields[1]),
    )
    assert mount[2] not in ("tmpfs", "ramfs"), "measure on a real disk: set TMPDIR"
    return path


@cache
def connect(journal: str, synchronous: str) -> sqlite3.Connection:
    """Open a database once and keep it open, as a service does."""
    database = sqlite3.connect(folder() / f"{journal}-{synchronous}.db")
    # SQLite reports the mode it really uses, and says nothing when it can't change it.
    assert database.execute(f"PRAGMA journal_mode={journal}").fetchone() == (journal,)
    database.execute(f"PRAGMA synchronous={synchronous}")
    assert database.execute("PRAGMA synchronous").fetchone() == (SYNCHRONOUS[synchronous],)
    database.execute("CREATE TABLE event (id INTEGER PRIMARY KEY, name TEXT, value REAL)")
    return database


def insert(journal: str, synchronous: str, rows_per_commit: int) -> int:
    database = connect(journal, synchronous)
    rows = [("click", i * 0.5) for i in range(rows_per_commit)]
    for _ in range(ROWS // rows_per_commit):
        with database:
            database.executemany("INSERT INTO event (name, value) VALUES (?, ?)", rows)
    return ROWS


def make_variants(rows: int) -> dict[str, Callable[[], int]]:
    return {
        "default": lambda: insert("delete", "FULL", rows),
        "synchronous=OFF, for comparison": lambda: insert("delete", "OFF", rows),
        "journal_mode=WAL": lambda: insert("wal", "FULL", rows),
        "WAL and synchronous=NORMAL": lambda: insert("wal", "NORMAL", rows),
        "WAL and synchronous=OFF, for comparison": lambda: insert("wal", "OFF", rows),
    }


CASES = {
    "500 commits of 1 row": make_variants(1),
    "50 commits of 10 rows": make_variants(10),
    "5 commits of 100 rows": make_variants(100),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

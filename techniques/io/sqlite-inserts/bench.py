"""Insert 500 and 50,000 rows into a table in a new SQLite file on disk."""

import sqlite3
import tempfile
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

INSERT = "INSERT INTO user VALUES (?, ?)"
FEW = [(i, f"user{i}") for i in range(500)]
MANY = [(i, f"user{i}") for i in range(50_000)]
Rows = Sequence[tuple[int, str]]


@contextmanager
def new_database(**options: Any) -> Generator[sqlite3.Connection]:
    with tempfile.TemporaryDirectory() as folder:
        database = sqlite3.connect(Path(folder) / "app.db", **options)
        database.execute("CREATE TABLE user (id INTEGER, name TEXT)")
        yield database
        database.close()


def count(database: sqlite3.Connection) -> int:
    return database.execute("SELECT count(*) FROM user").fetchone()[0]


def commit_each(rows: Rows) -> int:
    with new_database() as database:
        for row in rows:
            database.execute(INSERT, row)
            database.commit()
        return count(database)


def one_commit(rows: Rows) -> int:
    with new_database() as database:
        with database:
            for row in rows:
                database.execute(INSERT, row)
        return count(database)


def execute_many(rows: Rows, **options: Any) -> int:
    with new_database(**options) as database:
        with database:
            database.executemany(INSERT, rows)
        return count(database)


CASES: dict[str, dict[str, Callable[[], int]]] = {
    "500 rows": {
        "execute() and commit() for each row": lambda: commit_each(FEW),
        "execute() for each row, one commit": lambda: one_commit(FEW),
        "executemany(), one commit": lambda: execute_many(FEW),
        "the same with autocommit=True": lambda: execute_many(FEW, autocommit=True),
    },
    "50,000 rows": {
        "execute() for each row, one commit": lambda: one_commit(MANY),
        "executemany(), one commit": lambda: execute_many(MANY),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

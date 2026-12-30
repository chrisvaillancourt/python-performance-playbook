"""Insert 500 rows into a table in a new SQLite file on disk."""

import sqlite3
import tempfile
from pathlib import Path

ROWS = [(i, f"user{i}") for i in range(500)]


def insert(mode: str) -> int:
    with tempfile.TemporaryDirectory() as folder:
        database = sqlite3.connect(Path(folder) / "app.db")
        database.execute("CREATE TABLE user (id INTEGER, name TEXT)")
        if mode == "executemany":
            database.executemany("INSERT INTO user VALUES (?, ?)", ROWS)
        else:
            for row in ROWS:
                database.execute("INSERT INTO user VALUES (?, ?)", row)
                if mode == "commit each":
                    database.commit()
        database.commit()
        (count,) = database.execute("SELECT count(*) FROM user").fetchone()
        database.close()
    return count


VARIANTS = {
    "execute() and commit() for each row": lambda: insert("commit each"),
    "execute() for each row, one commit()": lambda: insert("one commit"),
    "executemany(), one commit()": lambda: insert("executemany"),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

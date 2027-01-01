"""Add up one column of a 5,000-row CSV file held in memory, with 4 and with 20 columns."""

import csv
import io
from collections.abc import Callable


def make_text(extra_columns: int) -> str:
    """Return a CSV file whose last line is blank, as in many files from other programs."""
    extra = [f"extra{i}" for i in range(extra_columns)]
    header = ["id", "name", *extra, "note", "amount"]
    rows = [[i, f"user{i}", *extra, "one, two", i * 7 % 100] for i in range(5000)]
    buffer = io.StringIO()
    csv.writer(buffer).writerows([header, *rows, []])
    return buffer.getvalue()


def dict_reader(text: str) -> int:
    return sum([int(row["amount"]) for row in csv.DictReader(io.StringIO(text))])


def reader_with_index(text: str) -> int:
    rows = csv.reader(io.StringIO(text))
    amount = next(rows).index("amount")
    return sum([int(row[amount]) for row in rows if row])


def reader_with_unpacking(text: str) -> int:
    rows = csv.reader(io.StringIO(text))
    next(rows)
    return sum([int(amount) for _id, _name, _note, amount in filter(None, rows)])


NARROW, WIDE = make_text(0), make_text(16)
CASES: dict[str, dict[str, Callable[[], int]]] = {
    "4 columns": {
        "csv.DictReader": lambda: dict_reader(NARROW),
        "csv.reader, column index from header": lambda: reader_with_index(NARROW),
        "csv.reader, unpack each row": lambda: reader_with_unpacking(NARROW),
    },
    "20 columns": {
        "csv.DictReader": lambda: dict_reader(WIDE),
        "csv.reader, column index from header": lambda: reader_with_index(WIDE),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Add up one column of a 5,000-row CSV file held in memory."""

import csv
import io

HEADER = ["id", "name", "note", "amount"]
ROWS = [[i, f"user{i}", "one, two", i * 7 % 100] for i in range(5000)]
buffer = io.StringIO()
csv.writer(buffer).writerows([HEADER, *ROWS])
TEXT = buffer.getvalue()


def dict_reader() -> int:
    return sum([int(row["amount"]) for row in csv.DictReader(io.StringIO(TEXT))])


def reader_with_index() -> int:
    rows = csv.reader(io.StringIO(TEXT))
    amount = next(rows).index("amount")
    return sum([int(row[amount]) for row in rows])


def reader_with_unpacking() -> int:
    rows = csv.reader(io.StringIO(TEXT))
    next(rows)
    return sum([int(amount) for _id, _name, _note, amount in rows])


VARIANTS = {
    "csv.DictReader": dict_reader,
    "csv.reader, column index from header": reader_with_index,
    "csv.reader, unpack each row": reader_with_unpacking,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

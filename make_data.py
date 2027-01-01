"""Write the warehouses, their stock and the events of one day for program.py.

Usage: python make_data.py FOLDER [--seed N] [--size N]

SIZE is the number of orders. The same seed and size give the same files.
"""

import argparse
import csv
import json
import random
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta, timezone
from itertools import accumulate
from pathlib import Path

DAY = datetime(2026, 3, 13, tzinfo=UTC)
WAREHOUSES = [
    ("BER", "Berlin", 52.52, 13.40),
    ("GOT", "Göteborg", 57.71, 11.97),
    ("LYS", "Lyon", 45.76, 4.84),
    ("MAD", "Madrid", 40.42, -3.70),
    ("MIL", "Milano", 45.46, 9.19),
    ("RTM", "Rotterdam", 51.92, 4.48),
    ("VIE", "Wien", 48.21, 16.37),
    ("WAW", "Warszawa", 52.23, 21.01),
]
# latitude, longitude and the number of customers in relation to the others
CITIES = [
    (41.39, 2.17, 16), (40.42, -3.70, 32), (37.39, -5.99, 7), (38.72, -9.14, 5),
    (48.86, 2.35, 40), (43.30, 5.37, 9), (45.76, 4.84, 10), (44.84, -0.58, 6), (47.22, -1.55, 5),
    (50.63, 3.06, 8), (50.85, 4.35, 14), (52.37, 4.90, 15), (51.92, 4.48, 12), (53.55, 9.99, 18),
    (52.52, 13.40, 36), (48.14, 11.58, 20), (50.94, 6.96, 20), (50.11, 8.68, 12), (51.34, 12.37, 6),
    (47.38, 8.54, 9), (46.20, 6.14, 5), (45.46, 9.19, 24), (41.90, 12.50, 22), (40.85, 14.27, 12),
    (48.21, 16.37, 19), (50.08, 14.44, 13), (47.50, 19.04, 14), (48.15, 17.11, 4),
    (52.23, 21.01, 18), (50.06, 19.94, 8), (51.11, 17.03, 6), (54.35, 18.65, 5), (54.69, 25.28, 3),
    (55.68, 12.57, 11), (59.33, 18.07, 14), (57.71, 11.97, 7), (59.91, 10.75, 8), (60.17, 24.94, 4),
]  # fmt: skip
FIRST_NAMES = """
    Ágnes Anna Bartłomiej Björn Carlos Chloé Elif François Giulia Hanna Inés Jürgen Karolína
    Łukasz Maria Noël Olga Peter Søren Tomás Zoë
""".split()
LAST_NAMES = """
    Andersson Brown Çelik Dvořák Fernández García Häkkinen Ivanova Jansen Kowalski Lefèvre
    Müller Nagy Nováková Petrov Rossi Sørensen Šimić Van~den~Berg Weiß
""".split()
PRODUCTS = 1200
# the relative number of events in each hour of the day
SHOP_HOURS = [2, 1, 1, 1, 1, 2, 4, 7, 9, 11, 12, 13, 13, 11, 10, 10, 11, 13, 15, 18, 20, 16, 9, 4]
WORK_HOURS = [0, 0, 0, 0, 1, 4, 8, 9, 8, 7, 6, 5, 4, 5, 5, 4, 3, 2, 1, 0, 0, 0, 0, 0]
Record = dict[str, object]


class DayMaker:
    def __init__(self, rng: random.Random, size: int) -> None:
        self.rng = rng
        self.size = size
        self.skus = [f"{rng.choice('ABCDEFGH')}-{number:05d}" for number in range(PRODUCTS)]
        rng.shuffle(self.skus)
        weights = [1 / (rank + 20) for rank in range(PRODUCTS)]
        self.cumulative_weights = list(accumulate(weights))
        # the units of a product that one warehouse can expect to ship in the day
        demand = 2.8 * size / len(WAREHOUSES) / sum(weights)
        self.demand = {sku: demand * w for sku, w in zip(self.skus, weights, strict=True)}
        cities = rng.choices(CITIES, weights=[city[2] for city in CITIES], k=max(1, size // 4))
        self.customers = [
            self.make_customer(latitude, longitude) for latitude, longitude, _ in cities
        ]

    def make_customer(self, latitude: float, longitude: float) -> Record:
        name = f"{self.rng.choice(FIRST_NAMES)} {self.rng.choice(LAST_NAMES)}".replace("~", " ")
        return {
            "customer": name,
            "latitude": round(self.rng.gauss(latitude, 0.25), 4),
            "longitude": round(self.rng.gauss(longitude, 0.35), 4),
        }

    def time(self, hours: Sequence[int]) -> datetime:
        hour = self.rng.choices(range(24), weights=hours)[0]
        return DAY + timedelta(hours=hour, seconds=self.rng.randrange(3600))

    def pick_sku(self) -> str:
        return self.rng.choices(self.skus, cum_weights=self.cumulative_weights)[0]

    def make_order(self, number: int) -> Record:
        line_count = self.rng.choices([1, 2, 3, 4, 6], weights=[45, 28, 15, 8, 4])[0]
        lines = [
            {"sku": self.pick_sku(), "quantity": self.rng.choice([1, 1, 1, 1, 2, 2, 3])}
            for _ in range(line_count)
        ]
        return {
            "type": "order",
            "id": f"O-{number:06d}",
            "time": self.time(SHOP_HOURS),
            **self.rng.choice(self.customers),
            "express": self.rng.random() < 0.15,
            "lines": lines,
        }

    def make_stock_change(self) -> Record:
        kind = self.rng.choices(["delivery", "return", "correction"], weights=[70, 22, 8])[0]
        sku = self.pick_sku()
        quantity = self.rng.choice([1, 1, 1, 2])
        if kind == "delivery":
            quantity = max(4, round(self.demand[sku] * self.rng.uniform(0.1, 0.3)))
        elif kind == "correction":
            quantity = self.rng.choice([-12, -5, -3, -2, -1, -1, -1, 1, 1, 2, 4])
        return {
            "type": kind,
            "time": self.time(WORK_HOURS),
            "warehouse": self.rng.choice(WAREHOUSES)[0],
            "sku": sku,
            "quantity": quantity,
        }

    def format_time(self, time: datetime) -> str:
        chance = self.rng.random()
        if chance < 0.80:
            return time.isoformat().replace("+00:00", "Z")
        if chance < 0.95:
            return time.astimezone(timezone(timedelta(hours=1))).isoformat()
        return time.replace(tzinfo=None).isoformat()

    def make_messy(self, event: Record) -> Record:
        """Return the event with a defect, or with a value that is merely written differently."""
        defects: list[Record] = [
            {"time": None},
            {"time": "13.03.2026 10:15"},
            {"type": "transfer"},
            {"warehouse": "XXX", "lines": []},
            {"quantity": 0, "latitude": None},
            {"quantity": "n/a", "longitude": "east"},
            {"id": "", "sku": self.pick_sku()},
            {"customer": None},
            {"customer": ""},
            {"source": "import", "note": "späte Meldung"},
        ]
        if event["type"] != "order":
            defects += [{"quantity": str(event["quantity"])}] * 3
        return event | self.rng.choice(defects)

    def make_lines(self) -> list[str]:
        """Return the events as JSON, roughly in the order of their time."""
        orders = [self.make_order(number) for number in range(1, self.size + 1)]
        changes = [self.make_stock_change() for _ in range(self.size // 4)]
        sent_twice = [dict(order) for order in orders if self.rng.random() < 0.002]
        recorded: list[tuple[datetime, int, str]] = []
        for position, event in enumerate(orders + changes + sent_twice):
            time = event["time"]
            assert isinstance(time, datetime)
            event["time"] = self.format_time(time)
            if self.rng.random() < 0.005:
                event = self.make_messy(event)
            line = json.dumps(event, ensure_ascii=self.rng.random() < 0.3)
            if self.rng.random() < 0.0005:
                line = self.rng.choice([line[: len(line) // 2], "[]", ""])
            delay = self.rng.expovariate(1 / 20) if self.rng.random() < 0.9 else 600
            recorded.append((time + timedelta(seconds=delay), position, line))
        return [line for _, _, line in sorted(recorded)]

    def make_stock(self) -> list[tuple[str, str, object]]:
        rows: list[tuple[str, str, object]] = []
        for warehouse, *_ in WAREHOUSES:
            for sku in sorted(self.skus):
                if self.rng.random() < 0.08:
                    continue
                expected = self.demand[sku] * self.rng.uniform(0.7, 1.5)
                quantity: object = round(expected) + self.rng.randint(0, 6)
                if self.rng.random() < 0.003:
                    quantity = self.rng.choice(["", "n/a", "-3", "12,5"])
                rows.append((warehouse, sku, quantity))
        rows.insert(len(rows) // 2, ("OLD", self.skus[0], 500))  # closed last year
        return rows

    def make_warehouses(self) -> list[tuple[str, str, float, float, int]]:
        pace = 40_000 / self.size
        return [
            (*warehouse, max(1, round(pace * self.rng.uniform(4, 9)))) for warehouse in WAREHOUSES
        ]


def write_csv(path: Path, header: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:  # as spreadsheets save it
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Write one day of warehouse events.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--size", type=int, default=50_000, help="number of orders")
    options = parser.parse_args()

    options.folder.mkdir(parents=True, exist_ok=True)
    day = DayMaker(random.Random(options.seed), options.size)
    header = ["id", "name", "latitude", "longitude", "seconds_per_line"]
    write_csv(options.folder / "warehouses.csv", header, day.make_warehouses())
    write_csv(options.folder / "stock.csv", ["warehouse", "sku", "quantity"], day.make_stock())
    text = "".join(line + "\n" for line in day.make_lines())
    (options.folder / "events.jsonl").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

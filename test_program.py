"""Tests for program.py. The expected values were worked out by hand from SPEC.md.

Most places are on the equator, where one degree is 6371 * pi / 180 = 111.195 km, and where a
truck needs 111 minutes for it.
"""

import json
import os
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import program
import pytest

PROGRAM = Path(program.__file__)


def at(clock: str, day: int = 13) -> datetime:
    return datetime.fromisoformat(f"2026-03-{day}T{clock}:00+00:00")


def order(
    order_id: str, clock: str, degrees: float, express: bool = False, **lines: int
) -> program.Order:
    service = program.EXPRESS if express else program.STANDARD
    return program.Order(order_id, at(clock), "Zoë", (0.0, degrees), service, Counter(lines))


def change(kind: str, clock: str, warehouse: str, sku: str, quantity: int) -> program.StockChange:
    return program.StockChange(at(clock), kind, warehouse, sku, quantity)


def warehouse(
    name: str, degrees: float, seconds_per_line: int = 60, **stock: int
) -> program.Warehouse:
    return program.Warehouse(name, (0.0, degrees), seconds_per_line, stock=Counter(stock))


def replay(warehouses: list[program.Warehouse], *events: program.Event) -> program.Simulation:
    simulation = program.Simulation({warehouse.id: warehouse for warehouse in warehouses})
    for event in events:
        simulation.handle(event)
    return simulation


def sources(simulation: program.Simulation) -> str:
    """Return the shipments in the order in which they were decided, such as '1A 2B'."""
    return " ".join(shipment.order.id + shipment.warehouse for shipment in simulation.shipments)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-03-13T08:30:15Z", datetime(2026, 3, 13, 8, 30, 15, tzinfo=UTC)),
        ("2026-03-13T00:30:00+01:00", datetime(2026, 3, 12, 23, 30, tzinfo=UTC)),
        ("2026-03-13T08:30:00", datetime(2026, 3, 13, 8, 30, tzinfo=UTC)),
    ],
)
def test_parse_time(text: str, expected: datetime) -> None:
    time = program.parse_time(text)
    assert time == expected
    assert time.utcoffset() == timedelta()


def test_distance() -> None:
    assert program.distance_km((0.0, 0.0), (0.0, 1.0)) == pytest.approx(111.194927, abs=1e-6)
    assert program.distance_km((90.0, 0.0), (0.0, 77.0)) == pytest.approx(10007.543398, abs=1e-6)
    assert program.distance_km((60.0, 5.0), (60.0, 5.0)) == 0
    # Spherical law of cosines: cos(c) = sin² 60° + cos² 60° * cos 90° = 0.75
    assert program.distance_km((60.0, 0.0), (60.0, 90.0)) == pytest.approx(4604.53989, abs=1e-5)


def test_read_warehouses(tmp_path: Path) -> None:
    (tmp_path / "warehouses.csv").write_text(
        "\ufeffid,name,latitude,longitude,seconds_per_line\nGOT,Göteborg,57.71,11.97,5\n"
        "BER,Berlin,52.52,13.4,7\n",
        encoding="utf-8",
    )
    (tmp_path / "stock.csv").write_text(
        "\ufeffwarehouse,sku,quantity\r\nBER,X,5\r\nBER,X,2\r\nGOT,X,3\r\nBER,Y,\r\nBER,Y,n/a\r\n"
        "BER,Z,-4\r\nOLD,X,9\r\nGOT,Y\r\nGOT,Ä,0\r\n",
        encoding="utf-8",
    )
    warehouses = program.read_warehouses(tmp_path)
    assert list(warehouses) == ["GOT", "BER"]
    assert warehouses["BER"].place == (52.52, 13.4)
    assert warehouses["BER"].seconds_per_line == 7
    assert +warehouses["BER"].stock == {"X": 7}
    assert +warehouses["GOT"].stock == {"X": 3}


def test_read_events_sorts_by_time_and_counts_malformed_lines(tmp_path: Path) -> None:
    place = {"latitude": "1.5", "longitude": 2}
    buy = {"type": "order", "id": "1", "time": "2026-03-13T09:00:00", "lines": [], **place}
    lines = [
        {"sku": "X", "quantity": 1},
        {"sku": "Y", "quantity": "2"},
        {"sku": "X", "quantity": 3},
    ]
    move = {"type": "delivery", "time": "2026-03-13T10:00:00+02:00", "warehouse": "A", "sku": "X"}
    records = [
        buy | {"lines": lines, "customer": None, "express": True},
        move | {"quantity": "4"},
        move | {"type": "correction", "quantity": -4},
        move | {"type": "return", "quantity": 1, "time": "2026-03-13T07:59:59Z"},
        buy | {"lines": lines[:1], "id": "2", "customer": "Łukasz", "time": "2026-03-13T08:00:00Z"},
        buy,  # from here on malformed
        buy | {"lines": [*lines, {"sku": "Z", "quantity": 0}]},
        buy | {"lines": lines, "id": ""},
        buy | {"lines": lines, "latitude": None},
        buy | {"lines": lines, "time": "13.03.2026 10:15"},
        move,
        move | {"quantity": 0},
        move | {"quantity": -1, "type": "return"},
        move | {"quantity": 1, "type": "transfer"},
        move | {"quantity": 1, "warehouse": "B"},
        [],
    ]
    text = "\n".join(json.dumps(record) for record in records) + '\n{"type": \n\n'
    (tmp_path / "events.jsonl").write_text(text, encoding="utf-8")
    events, malformed = program.read_events(tmp_path / "events.jsonl", {"A": warehouse("A", 0)})
    assert malformed == 13
    assert events == [
        program.StockChange(at("08:00") - timedelta(seconds=1), "return", "A", "X", 1),
        change("delivery", "08:00", "A", "X", 4),
        change("correction", "08:00", "A", "X", -4),
        program.Order("2", at("08:00"), "Łukasz", (1.5, 2.0), program.STANDARD, Counter("X")),
        program.Order(
            "1", at("09:00"), "(unknown)", (1.5, 2.0), program.EXPRESS, Counter("XXXXYY")
        ),
    ]


def test_arrival_and_delay() -> None:
    simulation = replay(
        [warehouse("A", 0, X=9, Y=9, seconds_per_line=90)],
        order("1", "08:00", 5, X=1, Y=3),  # 2 lines: 3 minutes; 555.97 km: 556 minutes
        order("2", "08:01", 1, express=True, X=1),  # starts at 8:03; 111 minutes
        order("3", "12:00", 13, X=1),  # 1445.53 km: 1446 minutes
    )
    arrivals = [shipment.arrival for shipment in simulation.shipments]
    assert arrivals == [
        at("17:19"),
        at("09:55") + timedelta(seconds=30),
        at("12:07", day=14) + timedelta(seconds=30),
    ]
    delays = [shipment.delay / timedelta(minutes=1) for shipment in simulation.shipments]
    assert delays == [559 - 1440, 114.5 - 480, 7.5]


def test_order_goes_to_the_nearest_warehouse_that_has_everything() -> None:
    simulation = replay(
        [warehouse("C", 4, X=9), warehouse("B", 0, X=9, Y=20), warehouse("A", 10, X=9, Y=5)],
        order("1", "08:00", 4, X=1),
        order("2", "08:00", 4, X=1, Y=1),  # C has no Y
        order("3", "08:00", 9, X=1, Y=4),  # A can give 3 units of Y
        order("4", "08:00", 9, X=3, Y=3),
        order("5", "23:00", 9, Y=1),  # now A has only 2 left
    )
    assert sources(simulation) == "1C 2B 3B 4A 5B"
    # The costs are 555.9746 and 555.9747 km, which is the same when rounded to 3 decimals.
    equal = [warehouse("B", 0, X=9), warehouse("A", 10.000001, X=9)]
    assert sources(replay(equal, order("1", "08:00", 5, X=1))) == "1A"


def test_backlog_makes_a_warehouse_less_attractive() -> None:
    def warehouses() -> list[program.Warehouse]:
        return [warehouse("A", 0, 3600, X=50), warehouse("B", 10, 3600, X=50)]

    # A is 222.39 km nearer: as much as 111.2 minutes of backlog for an express order.
    buys = [order(str(number), "08:00", 4, express=True, X=1) for number in range(1, 5)]
    assert sources(replay(warehouses(), *buys)) == "1A 2A 3B 4A"
    later = order("5", "09:10", 4, express=True, X=1)  # A has 110 minutes left, B 0
    assert sources(replay(warehouses(), *buys, later)) == "1A 2A 3B 4A 5A"
    # For a standard order it is worth 444.8 minutes.
    buys = [order(str(number), "08:00", 4, X=1) for number in range(1, 11)]
    assert sources(replay(warehouses(), *buys)) == "1A 2A 3A 4A 5A 6A 7A 8A 9B 10A"


def test_standard_orders_leave_two_units_for_express_orders() -> None:
    simulation = replay(
        [warehouse("A", 0, X=4), warehouse("B", 10, X=3)],
        order("1", "08:00", 0, X=2),
        order("2", "08:00", 0, X=1),
        order("3", "08:00", 0, express=True, X=2),
        order("4", "08:00", 0, X=1),
    )
    assert sources(simulation) == "1A 2B 3A"
    assert [list(w.waiting) for w in simulation.warehouses.values()] == [["4"], []]


def test_waiting_orders_are_served_by_age() -> None:
    simulation = replay(
        [warehouse("A", 0, X=3), warehouse("B", 1, X=1, Y=1)],
        order("1", "08:00", 0, express=True, X=2, Y=2),  # A can give 2 units, and B also 2
        order("2", "08:01", 0, express=True, X=2),  # A has 3 units, and holds 2 of them
        change("delivery", "08:02", "A", "Y", 1),
        change("return", "08:03", "A", "X", 1),
        change("delivery", "08:04", "A", "Y", 1),
    )
    assert sources(simulation) == "2A 1A"
    assert [s.arrival for s in simulation.shipments] == [at("08:04"), at("08:06")]
    a, b = simulation.warehouses.values()
    assert +a.stock == {} and +a.reserved == {} and +b.stock == {"X": 1, "Y": 1}

    simulation = replay(
        [warehouse("A", 0)],
        order("1", "08:00", 0, X=1),
        order("2", "08:01", 0, express=True, X=2),
        order("3", "08:02", 0, express=True, X=2),
        change("delivery", "08:03", "A", "X", 2),  # none for 1, which must leave 2 units
        change("delivery", "08:04", "A", "X", 4),  # 1 for 1, 2 for 3
        order("4", "08:05", 0, express=True, X=1),
    )
    assert sources(simulation) == "2A 1A 3A 4A"
    assert simulation.warehouses["A"].stock["X"] == 0


def test_expired_reservation_is_canceled_and_its_units_go_to_the_next_order() -> None:
    simulation = replay(
        [warehouse("A", 0, X=1), warehouse("B", 10)],
        order("1", "08:00", 0, express=True, X=2),  # holds the unit until 8:30
        order("2", "08:10", 0, express=True, X=1),  # would wait until 8:40
        order("3", "08:00", 0, X=1),  # would wait until 9:30
        change("delivery", "09:30", "A", "X", 9),  # too late for 3
    )
    assert sources(simulation) == "2A"
    assert simulation.shipments[0].arrival == at("08:31")
    assert [order.id for order in simulation.canceled] == ["1", "3"]
    assert simulation.movements == [
        change("shipment", "08:30", "A", "X", -1),
        change("delivery", "09:30", "A", "X", 9),
    ]


def test_order_gets_a_last_chance_in_another_warehouse() -> None:
    simulation = replay(
        [warehouse("A", 0, X=3), warehouse("B", 10)],
        order("1", "08:00", 0, X=4),  # waits in A, which can give 1 unit, until 9:30
        change("delivery", "08:30", "B", "X", 10),
        change("delivery", "11:00", "A", "X", 1),
    )
    assert sources(simulation) == "1B"
    # 1111.95 km: 1112 minutes from 9:31
    assert simulation.shipments[0].arrival == at("04:03", day=14)
    a, b = simulation.warehouses.values()
    assert (a.stock["X"], a.reserved["X"], b.stock["X"]) == (4, 0, 6)


def test_corrections_cannot_take_reserved_units() -> None:
    simulation = replay(
        [warehouse("A", 0, X=5)],
        order("1", "08:00", 0, express=True, X=3, Y=1),
        change("correction", "08:05", "A", "X", -9),
        change("correction", "08:06", "A", "Z", -1),
        change("correction", "08:07", "A", "Y", 1),
    )
    assert simulation.movements == [
        change("correction", "08:05", "A", "X", -2),
        change("correction", "08:06", "A", "Z", 0),
        change("correction", "08:07", "A", "Y", 1),
        change("shipment", "08:07", "A", "X", -3),
        change("shipment", "08:07", "A", "Y", -1),
    ]
    assert simulation.warehouses["A"].stock.total() == 0


def test_repeated_orders_are_ignored() -> None:
    simulation = replay(
        [warehouse("A", 0, X=9)],
        order("1", "08:00", 0, express=True, X=1),
        order("1", "08:01", 0, express=True, X=2),
        order("2", "08:02", 0, express=True, Y=1),
        order("2", "08:03", 0, express=True, X=1),
        order("2", "09:00", 0, express=True, X=1),
    )
    assert sources(simulation) == "1A"
    assert [order.id for order in simulation.canceled] == ["2"]
    assert simulation.warehouses["A"].stock["X"] == 8


def test_late_orders_are_listed_by_delay_and_id() -> None:
    names = "kjihgfedcba"
    simulation = replay(
        [warehouse("A", 0, seconds_per_line=40, X=50, Y=9, Z=9)],
        # 40 seconds + 1112 minutes: 632 full minutes late
        *(order(name, f"08:{2 * i:02d}", 10, True, X=1) for i, name in enumerate(names)),
        order("y", "10:00", 12.932, X=1, Y=1, Z=1),  # 2 + 1438 minutes: just in time
        order("z", "12:00", 11, True, X=1),  # 40 seconds + 1223 minutes
    )
    assert program.describe_orders(simulation) == [
        "Orders: 13 shipped, 12 of them late, 0 canceled, 0 still waiting",
        "Late orders",
        "  z | Zoë | A | 743 min late",
        *(f"  {name} | Zoë | A | 632 min late" for name in "abcdefghi"),
    ]


def test_whole_program(tmp_path: Path) -> None:
    (tmp_path / "warehouses.csv").write_text(
        "id,name,latitude,longitude,seconds_per_line\nB,Łódź,0,10,120\nA,Göteborg,0,0,60\n",
        encoding="utf-8",
    )
    (tmp_path / "stock.csv").write_text("warehouse,sku,quantity\nA,X,5\nA,Y,1\nB,X,3\n")

    def buy(order_id: str, clock: str, longitude: float, **lines: int) -> dict[str, object]:
        rows = [{"sku": sku, "quantity": quantity} for sku, quantity in lines.items()]
        place = {"latitude": 0, "longitude": longitude}
        time = f"2026-03-13T{clock}:00Z"
        return {"type": "order", "id": order_id, "time": time, "lines": rows, **place}

    def move(kind: str, clock: str, name: str, sku: str, quantity: int) -> dict[str, object]:
        time = f"2026-03-13T{clock}:00"
        return {"type": kind, "time": time, "warehouse": name, "sku": sku, "quantity": quantity}

    events = [
        # The file is not in the order of time.
        buy("O-4", "09:30", 30, X=2) | {"customer": "Łukasz", "express": True},
        buy("O-1", "08:00", 1, X=2) | {"customer": "Zoë", "express": False},
        buy("O-2", "08:30", 10, X=3) | {"customer": None, "express": True},
        move("correction", "", "A", "Y", -5) | {"time": "2026-03-13T09:00:00+01:00"},  # at 8:00
        buy("O-3", "09:00", 2, X=2, Y=1),  # A holds 1 X
        move("delivery", "10:00", "A", "Y", 4),  # 1 Y for O-3
        move("return", "10:15", "A", "X", 1),  # A must keep 2 X
        move("delivery", "10:20", "A", "X", 2),  # completes O-3
        {"type": "delivery"},
        buy("O-5", "10:40", 9, Y=9),  # canceled at 12:10
        buy("O-1", "11:00", 1, X=2),
        buy("O-6", "12:10", 5, Z=1) | {"express": True},
        move("delivery", "12:30", "B", "X", 2),
        buy("O-7", "12:30", 1),
    ]
    text = "".join(json.dumps(event, ensure_ascii=False) + "\n" for event in events)
    (tmp_path / "events.jsonl").write_text(text, encoding="utf-8")
    # O-1: 1 + 111 minutes, O-2: 2 + 0, O-3: 80 until 10:20, then 2 + 222, O-4: 1 + 3336
    expected = """\
Events: 12, and 2 malformed
Orders: 4 shipped, 1 of them late, 1 canceled, 1 still waiting
Late orders
  O-4 | Łukasz | A | 2857 min late
Warehouses
  A: 3 orders, median 304 min
    delivery +6, return +1, correction -1, shipment -7, stock at the end 5
  B: 1 orders, median 2 min
    delivery +2, return +0, correction +0, shipment -3, stock at the end 2
Busiest hours
  2026-03-13 10:00: 10 units
  2026-03-13 08:00: 6 units
  2026-03-13 09:00: 2 units
  2026-03-13 12:00: 2 units
"""
    for hash_seed in ("0", "12345"):
        environment = os.environ | {"PYTHONHASHSEED": hash_seed, "PYTHONUTF8": "1"}
        command = [sys.executable, str(PROGRAM), str(tmp_path)]
        result = subprocess.run(command, capture_output=True, env=environment, check=True)
        assert result.stdout.decode("utf-8").replace("\r\n", "\n") == expected

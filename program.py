"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)
"""

import csv
import heapq
import json
import math
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median
from typing import Any

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
MINUTE = timedelta(minutes=1)
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange


@dataclass(frozen=True)
class Service:
    """The rules for one kind of shipping."""

    promise: timedelta  # from the order to its arrival
    patience: timedelta  # how long an order waits for missing units
    km_per_backlog_minute: float  # how much farther we drive to avoid a minute of backlog
    units_left: int  # units of each product that such an order must leave in the warehouse


EXPRESS = Service(timedelta(hours=8), timedelta(minutes=30), 2.0, 0)
STANDARD = Service(timedelta(hours=24), timedelta(minutes=90), 0.5, 2)


@dataclass
class Order:
    id: str
    time: datetime
    customer: str
    place: Place
    service: Service
    lines: Counter[str]
    held: Counter[str] = field(default_factory=Counter)  # units reserved while the order waits


@dataclass(frozen=True)
class StockChange:
    time: datetime
    kind: str
    warehouse: str
    sku: str
    quantity: int


@dataclass(frozen=True)
class Shipment:
    order: Order
    warehouse: str
    arrival: datetime
    delay: timedelta  # negative if the order arrives early


@dataclass
class Warehouse:
    id: str
    place: Place
    seconds_per_line: int
    busy_until: datetime = datetime.min.replace(tzinfo=UTC)
    stock: Counter[str] = field(default_factory=Counter)
    reserved: Counter[str] = field(default_factory=Counter)
    waiting: dict[str, Order] = field(default_factory=dict)

    def available(self, sku: str, service: Service) -> int:
        return max(0, self.stock[sku] - self.reserved[sku] - service.units_left)

    def count_fillable(self, order: Order) -> int:
        return sum(min(n, self.available(sku, order.service)) for sku, n in order.lines.items())

    def cost(self, order: Order, now: datetime) -> float:
        """Return the distance to the customer, with an extra for the work that is still open."""
        backlog = max(self.busy_until - now, timedelta()) / MINUTE
        distance = distance_km(self.place, order.place)
        return round(distance + backlog * order.service.km_per_backlog_minute, 3)


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1, lambda1, phi2, lambda2 = map(math.radians, (*start, *end))
    half_phi, half_lambda = (phi2 - phi1) / 2, (lambda2 - lambda1) / 2
    a = math.sin(half_phi) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(half_lambda) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.order_ids: set[str] = set()
        self.movements: list[StockChange] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[datetime, str, str]] = []

    def handle(self, event: Event) -> None:
        self.expire_reservations(event.time)
        if isinstance(event, StockChange):
            self.change_stock(event)
        elif event.id not in self.order_ids:
            self.order_ids.add(event.id)
            if not self.ship_from_best(event, event.time):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: datetime) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        units = order.lines.total()
        ready = [w for w in self.warehouses.values() if w.count_fillable(order) == units]
        if ready:
            self.ship(order, min(ready, key=lambda w: (w.cost(order, now), w.id)), now)
        return bool(ready)

    def ship(self, order: Order, warehouse: Warehouse, now: datetime) -> None:
        for sku, quantity in order.lines.items():
            warehouse.stock[sku] -= quantity
            self.movements.append(StockChange(now, "shipment", warehouse.id, sku, -quantity))
        work = timedelta(seconds=warehouse.seconds_per_line * len(order.lines))
        warehouse.busy_until = max(warehouse.busy_until, now) + work
        hours = distance_km(warehouse.place, order.place) / TRUCK_KM_PER_HOUR
        arrival = warehouse.busy_until + round(hours * 60) * MINUTE
        delay = arrival - order.time - order.service.promise
        self.shipments.append(Shipment(order, warehouse.id, arrival, delay))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        warehouse = min(
            self.warehouses.values(),
            key=lambda w: (-w.count_fillable(order), w.cost(order, order.time), w.id),
        )
        warehouse.waiting[order.id] = order
        expiration = order.time + order.service.patience
        heapq.heappush(self.expirations, (expiration, order.id, warehouse.id))
        for sku in order.lines:
            self.serve_waiting(warehouse, sku, order.time)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: datetime) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        for order in list(warehouse.waiting.values()):
            missing = order.lines[sku] - order.held[sku]
            quantity = min(missing, warehouse.available(sku, order.service))
            if quantity > 0:
                order.held[sku] += quantity
                warehouse.reserved[sku] += quantity
                if order.held == order.lines:
                    del warehouse.waiting[order.id]
                    warehouse.reserved.subtract(order.held)
                    self.ship(order, warehouse, now)

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heapq.heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            order = warehouse.waiting.pop(order_id, None)
            if order is not None:
                warehouse.reserved.subtract(order.held)
                if not self.ship_from_best(order, expiration):
                    self.canceled.append(order)
                for sku in order.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        warehouse = self.warehouses[change.warehouse]
        unreserved = warehouse.stock[change.sku] - warehouse.reserved[change.sku]
        change = replace(change, quantity=max(change.quantity, -unreserved))
        warehouse.stock[change.sku] += change.quantity
        self.movements.append(change)
        self.serve_waiting(warehouse, change.sku, change.time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


def parse_order(record: dict[str, Any]) -> Order:
    lines: Counter[str] = Counter()
    for line in record["lines"]:
        lines[line["sku"]] += int(line["quantity"])
    if not record["id"] or not lines or min(lines.values()) <= 0:
        raise ValueError("an order needs an id, and a positive quantity of something")
    return Order(
        id=record["id"],
        time=parse_time(record["time"]),
        customer=record.get("customer") or "(unknown)",
        place=(float(record["latitude"]), float(record["longitude"])),
        service=EXPRESS if record.get("express") else STANDARD,
        lines=lines,
    )


def parse_stock_change(record: dict[str, Any], warehouses: dict[str, Warehouse]) -> StockChange:
    kind, warehouse, quantity = record["type"], record["warehouse"], int(record["quantity"])
    is_positive = quantity > 0 or kind == "correction"
    if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
        raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
    return StockChange(parse_time(record["time"]), kind, warehouse, record["sku"], quantity)


def read_events(path: Path, warehouses: dict[str, Warehouse]) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    events: list[Event] = []
    malformed = 0
    with path.open(encoding="utf-8") as lines:
        for line in lines:
            try:
                record = json.loads(line)
                if record["type"] == "order":
                    events.append(parse_order(record))
                else:
                    events.append(parse_stock_change(record, warehouses))
            except (KeyError, TypeError, ValueError):
                malformed += 1
    return sorted(events, key=lambda event: event.time), malformed


def read_warehouses(folder: Path) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses: dict[str, Warehouse] = {}
    with (folder / "warehouses.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            place = float(row["latitude"]), float(row["longitude"])
            warehouses[row["id"]] = Warehouse(row["id"], place, int(row["seconds_per_line"]))
    with (folder / "stock.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            quantity = row["quantity"] or ""
            if row["warehouse"] in warehouses and quantity.isdecimal():
                warehouses[row["warehouse"]].stock[row["sku"]] += int(quantity)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    late = [shipment for shipment in simulation.shipments if shipment.delay > timedelta()]
    late.sort(key=lambda shipment: (-shipment.delay, shipment.order.id))
    waiting = sum(len(warehouse.waiting) for warehouse in simulation.warehouses.values())
    lines = [
        f"Orders: {len(simulation.shipments)} shipped, {len(late)} of them late, "
        f"{len(simulation.canceled)} canceled, {waiting} still waiting",
        "Late orders",
    ]
    for shipment in late[:ROWS_SHOWN]:
        order, minutes = shipment.order, shipment.delay // MINUTE
        lines.append(f"  {order.id} | {order.customer} | {shipment.warehouse} | {minutes} min late")
    return lines


def describe_warehouses(simulation: Simulation) -> list[str]:
    minutes: dict[str, list[float]] = defaultdict(list)
    for shipment in simulation.shipments:
        minutes[shipment.warehouse].append((shipment.arrival - shipment.order.time) / MINUTE)
    units: Counter[tuple[str, str]] = Counter()
    for movement in simulation.movements:
        units[movement.warehouse, movement.kind] += movement.quantity
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{k} {units[warehouse_id, k]:+}" for k in (*CHANGE_KINDS, "shipment"))
        typical = f"{median(minutes[warehouse_id]):.0f} min" if minutes[warehouse_id] else "-"
        lines.append(f"  {warehouse_id}: {len(minutes[warehouse_id])} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[StockChange]) -> list[str]:
    units: Counter[datetime] = Counter()
    for movement in movements:
        units[movement.time.replace(minute=0, second=0, microsecond=0)] += abs(movement.quantity)
    busiest = sorted(units.items(), key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {n} units" for hour, n in busiest)]


def main() -> None:
    folder = Path(sys.argv[1])
    simulation = Simulation(read_warehouses(folder))
    events, malformed = read_events(folder / "events.jsonl", simulation.warehouses)
    for event in events:
        simulation.handle(event)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report))


if __name__ == "__main__":
    main()

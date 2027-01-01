"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The program is written for speed. The events are parsed by several processes, which also work out
the distances to the warehouses. One process then replays them, because each decision depends on
the ones before. Modules that are slow to import (json, csv, dataclasses, pathlib) are avoided.
"""

import gc
import marshal
import os
import sys
from _csv import reader as csv_reader  # csv itself would import re
from _json import make_scanner  # so would json
from collections import Counter, namedtuple
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from io import StringIO
from math import asin, cos, radians, sin, sqrt
from operator import attrgetter, itemgetter

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
MINUTE = timedelta(minutes=1)
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
PROCESSES = 4
MIN_BYTES_PER_PROCESS = 200_000  # starting a process isn't worth it for less
ROUNDING_SLACK_KM = 0.002  # costs that differ by more also differ when rounded to 3 decimals

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange
type Ranking = tuple[tuple[float, ...], tuple[int, ...]]  # see rank_warehouses

# The rules for one kind of shipping:
#   promise: time from the order to its arrival
#   patience: how long an order waits for missing units
#   km_per_backlog_minute: how much farther we drive to avoid a minute of backlog
#   units_left: units of each product that such an order must leave in the warehouse
Service = namedtuple("Service", "promise patience km_per_backlog_minute units_left")
EXPRESS = Service(timedelta(hours=8), timedelta(minutes=30), 2.0, 0)
STANDARD = Service(timedelta(hours=24), timedelta(minutes=90), 0.5, 2)

StockChange = namedtuple("StockChange", "time kind warehouse sku quantity")


class DurationCache(dict[int, timedelta]):
    """Durations by their number of seconds, which takes less time than to make them anew."""

    def __missing__(self, seconds: int) -> timedelta:
        duration = self[seconds] = timedelta(seconds=seconds)
        return duration


SECONDS = DurationCache()


class Order:
    __slots__ = ("customer", "held", "id", "lines", "place", "ranking", "service", "time")

    def __init__(
        self,
        id: str,
        time: datetime,
        customer: str,
        place: Place,
        service: Service,
        lines: dict[str, int],
        ranking: Ranking | None = None,
    ) -> None:
        self.id = id
        self.time = time
        self.customer = customer
        self.place = place
        self.service = service
        self.lines = lines
        self.ranking = ranking  # the simulation adds it if it is missing
        self.held: dict[str, int] | None = None  # units reserved, once the order has to wait

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Order):
            return NotImplemented
        fields = attrgetter("id", "time", "customer", "place", "service", "lines", "held")
        return fields(self) == fields(other)


class Shipment:
    __slots__ = ("arrival", "delay", "order", "warehouse")

    def __init__(self, order: Order, warehouse: str, arrival: datetime, delay: timedelta) -> None:
        self.order = order
        self.warehouse = warehouse
        self.arrival = arrival
        self.delay = delay  # negative if the order arrives early


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: Counter[str] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.busy_until = datetime.min.replace(tzinfo=UTC)
        self.stock = Counter() if stock is None else stock
        self.reserved: Counter[str] = Counter()
        self.waiting: dict[str, Order] = {}
        # The same orders for each product, so that a delivery finds them without a search
        self.waiting_for: dict[str, dict[str, Order]] = {}

    def available(self, sku: str, service: Service) -> int:
        units = self.stock.get(sku, 0) - self.reserved.get(sku, 0) - service.units_left
        return max(0, units)

    def count_fillable(self, order: Order) -> int:
        return sum(min(n, self.available(sku, order.service)) for sku, n in order.lines.items())

    def start_waiting(self, order: Order) -> None:
        order.held = {}
        self.waiting[order.id] = order
        for sku in order.lines:
            self.waiting_for.setdefault(sku, {})[order.id] = order

    def stop_waiting(self, order: Order) -> None:
        """Forget the order, and free the units that it holds."""
        del self.waiting[order.id]
        for sku in order.lines:
            del self.waiting_for[sku][order.id]
        self.reserved.subtract(order.held)


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1, lambda1, phi2, lambda2 = map(radians, (*start, *end))
    a = (
        sin((phi2 - phi1) / 2) ** 2
        + cos(phi1) * cos(phi2) * sin((lambda2 - lambda1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def make_ranker(starts: list[Place]) -> Callable[[float, float], Ranking]:
    """Return a function that ranks the warehouses at the given places for a customer.

    It returns the distances in ascending order, and the positions of the warehouses in the list.
    """
    # The formula is that of distance_km. What depends only on the warehouse is computed once.
    origins = [(radians(phi), radians(lam), cos(radians(phi))) for phi, lam in starts]
    everyone = range(len(starts))
    known_positions: dict[tuple[int, ...], tuple[int, ...]] = {}

    def rank_warehouses(latitude: float, longitude: float) -> Ranking:
        phi2, lambda2 = radians(latitude), radians(longitude)
        cos_phi2 = cos(phi2)
        distances = [
            2
            * EARTH_RADIUS_KM
            * asin(
                sqrt(
                    sin((phi2 - phi1) / 2) ** 2
                    + cos_phi1 * cos_phi2 * sin((lambda2 - lambda1) / 2) ** 2
                )
            )
            for phi1, lambda1, cos_phi1 in origins
        ]
        positions = tuple(sorted(everyone, key=distances.__getitem__))
        # There are few different orders. marshal writes a shared object only once.
        positions = known_positions.setdefault(positions, positions)
        distances.sort()
        return tuple(distances), positions

    return rank_warehouses


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.warehouse_list = list(warehouses.values())  # Ranking refers to these positions
        self.rank_warehouses = make_ranker([w.place for w in self.warehouse_list])
        self.order_ids: set[str] = set()
        # Plain tuples with the fields of StockChange, which take a fraction of the time to make
        self.movements: list[tuple[datetime, str, str, str, int]] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[datetime, str, str]] = []

    def handle(self, event: Event) -> None:
        expirations = self.expirations
        if expirations and expirations[0][0] <= event.time:
            self.expire_reservations(event.time)
        if isinstance(event, StockChange):
            self.change_stock(event)
        elif event.id not in self.order_ids:
            self.order_ids.add(event.id)
            if event.ranking is None:
                event.ranking = self.rank_warehouses(*event.place)
            if not self.ship_from_best(event, event.time):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: datetime) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had.

        The nearest warehouses come first. As the cost is never below the distance, the search
        ends where the distance alone exceeds the best cost.
        """
        warehouses = self.warehouse_list
        _, _, km_per_backlog_minute, units_left = order.service
        lines = order.lines.items()
        best = None
        best_cost = best_distance = 0.0
        for distance, position in zip(*order.ranking):
            if best is not None and distance > best_cost + ROUNDING_SLACK_KM:
                break
            warehouse = warehouses[position]
            stock, reserved = warehouse.stock, warehouse.reserved
            for sku, quantity in lines:
                units = stock.get(sku, 0) - units_left
                if units < quantity or (sku in reserved and units - reserved[sku] < quantity):
                    break
            else:
                cost = distance
                if warehouse.busy_until > now:
                    cost += (warehouse.busy_until - now) / MINUTE * km_per_backlog_minute
                # Rounding is slow, and it only matters if the costs are almost the same.
                if (
                    best is None
                    or cost < best_cost - ROUNDING_SLACK_KM
                    or (
                        cost <= best_cost + ROUNDING_SLACK_KM
                        and (round(cost, 3), warehouse.id) < (round(best_cost, 3), best.id)
                    )
                ):
                    best, best_cost, best_distance = warehouse, cost, distance
        if best is None:
            return False
        self.ship(order, best, best_distance, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, distance: float, now: datetime) -> None:
        stock, warehouse_id, lines = warehouse.stock, warehouse.id, order.lines
        for sku, quantity in lines.items():
            stock[sku] -= quantity
            self.movements.append((now, "shipment", warehouse_id, sku, -quantity))
        start = warehouse.busy_until
        if start < now:
            start = now
        ready = start + SECONDS[warehouse.seconds_per_line * len(lines)]
        warehouse.busy_until = ready
        arrival = ready + SECONDS[60 * round(distance / TRUCK_KM_PER_HOUR * 60)]
        delay = arrival - order.time - order.service.promise
        self.shipments.append(Shipment(order, warehouse_id, arrival, delay))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, km_per_backlog_minute = order.time, order.service.km_per_backlog_minute
        choices = []
        for distance, position in zip(*order.ranking):
            warehouse = self.warehouse_list[position]
            backlog = max(warehouse.busy_until - now, timedelta()) / MINUTE
            cost = round(distance + backlog * km_per_backlog_minute, 3)
            choices.append((-warehouse.count_fillable(order), cost, warehouse.id))
        warehouse = self.warehouses[min(choices)[2]]
        warehouse.start_waiting(order)
        heappush(self.expirations, (now + order.service.patience, order.id, warehouse.id))
        for sku in order.lines:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: datetime) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        orders = warehouse.waiting_for.get(sku)
        if not orders:
            return
        for order in list(orders.values()):
            held = order.held
            missing = order.lines[sku] - held.get(sku, 0)
            if missing and (quantity := min(missing, warehouse.available(sku, order.service))):
                held[sku] = held.get(sku, 0) + quantity
                warehouse.reserved[sku] += quantity
                if held == order.lines:
                    warehouse.stop_waiting(order)
                    distance = distance_km(warehouse.place, order.place)
                    self.ship(order, warehouse, distance, now)

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            order = warehouse.waiting.get(order_id)
            if order is not None:
                warehouse.stop_waiting(order)
                if not self.ship_from_best(order, expiration):
                    self.canceled.append(order)
                for sku in order.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        time, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        if quantity < 0:
            unreserved = warehouse.stock[sku] - warehouse.reserved[sku]
            quantity = max(quantity, -unreserved)
        warehouse.stock[sku] += quantity
        self.movements.append((time, kind, warehouse_id, sku, quantity))
        self.serve_waiting(warehouse, sku, time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    if time.tzinfo is UTC:
        return time
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


class JsonOptions:
    """What json.JSONDecoder passes to its scanner."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = float


def parse_lines(
    lines: list[str], warehouses: dict[str, Warehouse]
) -> tuple[list[datetime], list[tuple], int]:
    """Return the times of the events in ascending order, their other fields, and the number of
    malformed lines. The fields are those that make_events expects."""
    scan = make_scanner(JsonOptions)
    rank_warehouses = make_ranker([warehouse.place for warehouse in warehouses.values()])
    rankings: dict[Place, Ranking] = {}
    # One string object for each product: marshal writes it once, and its hash is computed once.
    skus: dict[str, str] = {}
    events: list[tuple[datetime, tuple]] = []
    malformed = 0
    for line in lines:
        try:
            if line[-1:] != "}" or line[0] != "{":
                line = line.strip(" \t")
                if line[-1:] != "}":  # not an object
                    raise ValueError("an event must be a JSON object")
            record, end = scan(line, 0)
            if end != len(line):
                raise ValueError("there is something after the JSON object")
            kind = record["type"]
            if kind == "order":
                units: dict[str, int] = {}
                for item in record["lines"]:
                    sku = item["sku"]
                    sku = skus.setdefault(sku, sku)
                    units[sku] = units.get(sku, 0) + int(item["quantity"])
                if not record["id"] or not units or min(units.values()) <= 0:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                time = parse_time(record["time"])
                place = float(record["latitude"]), float(record["longitude"])
                ranking = rankings.get(place)
                if ranking is None:
                    ranking = rankings[place] = rank_warehouses(*place)
                customer = record.get("customer") or "(unknown)"
                is_express = bool(record.get("express"))
                fields = record["id"], customer, place, is_express, units, ranking
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                time = parse_time(record["time"])
                fields = kind, warehouse, record["sku"], quantity
            events.append((time, fields))
        except (KeyError, TypeError, ValueError, StopIteration):  # the last one is from scan
            malformed += 1
    events.sort(key=itemgetter(0))
    return [time for time, _ in events], [fields for _, fields in events], malformed


def make_events(times: list[datetime], rows: list[tuple]) -> list[Event]:
    events: list[Event] = []
    for time, fields in zip(times, rows):
        if len(fields) == 4:
            events.append(StockChange(time, *fields))
        else:
            order_id, customer, place, is_express, lines, ranking = fields
            service = EXPRESS if is_express else STANDARD
            events.append(Order(order_id, time, customer, place, service, lines, ranking))
    return events


def read_lines(path: str, start: int, end: int) -> list[str]:
    """Return the lines that begin at the positions from start to end (exclusive) of the file."""
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            file.readline()  # belongs to the part before, unless it is only the line break
            start = file.tell()
        data = file.read(max(0, end - start))
        if data and data[-1:] != b"\n":
            data += file.readline()
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    lines = data.decode("utf-8").split("\n")
    if not lines[-1]:
        del lines[-1]  # there is no line after the last line break
    return lines


def start_parser(path: str, start: int, end: int, warehouses: dict[str, Warehouse]) -> tuple:
    """Parse a part of the file in a new process, and return its id and a pipe with the result."""
    read_end, write_end = os.pipe()
    pid = os.fork()
    if pid:
        os.close(write_end)
        return pid, open(read_end, "rb", buffering=0)
    status = 1
    try:
        times, rows, malformed = parse_lines(read_lines(path, start, end), warehouses)
        with open(write_end, "wb", buffering=0) as pipe:
            result = memoryview(marshal.dumps(([t.isoformat() for t in times], rows, malformed)))
            while result:
                result = result[pipe.write(result) :]
        status = 0
    finally:
        os._exit(status)  # without the cleanup, and without returning to the caller


def read_events(path: str, warehouses: dict[str, Warehouse]) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    size = os.stat(path).st_size
    parts = max(1, min(PROCESSES, size // MIN_BYTES_PER_PROCESS))
    bounds = [size * i // parts for i in range(parts + 1)]
    parsers = [start_parser(path, bounds[i], bounds[i + 1], warehouses) for i in range(1, parts)]
    times, rows, malformed = parse_lines(read_lines(path, 0, bounds[1]), warehouses)
    events = make_events(times, rows)
    for pid, pipe in parsers:
        with pipe:
            result = pipe.read()
        if os.waitpid(pid, 0)[1]:
            raise RuntimeError("a process that parses events has failed")
        texts, rows, more_malformed = marshal.loads(result)
        events += make_events(map(datetime.fromisoformat, texts), rows)
        malformed += more_malformed
    events.sort(key=attrgetter("time"))  # fast, as each part is sorted already
    return events, malformed


def read_csv(path: str, columns: list[str]) -> list[list[str | None]]:
    """Return the given columns of each row, with None where the row is too short."""
    with open(path, "rb") as file:
        text = file.read().decode("utf-8").removeprefix("\ufeff")
    rows = csv_reader(StringIO(text, newline=""))
    header = next(rows, columns)
    positions = [header.index(column) for column in columns]
    width = max(positions) + 1
    return [
        [row[i] if i < len(row) else None for i in positions]
        if len(row) < width
        else [row[i] for i in positions]
        for row in rows
        if row
    ]


def read_warehouses(folder: str) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses: dict[str, Warehouse] = {}
    columns = ["id", "latitude", "longitude", "seconds_per_line"]
    for name, latitude, longitude, seconds in read_csv(f"{folder}/warehouses.csv", columns):
        warehouses[name] = Warehouse(name, (float(latitude), float(longitude)), int(seconds))
    for name, sku, units in read_csv(f"{folder}/stock.csv", ["warehouse", "sku", "quantity"]):
        if name in warehouses and units and units.isdecimal():
            stock = warehouses[name].stock
            stock[sku] = stock.get(sku, 0) + int(units)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    on_time = timedelta()
    late = [shipment for shipment in simulation.shipments if shipment.delay > on_time]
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


def median(values: list[float]) -> float:
    """Return the same as statistics.median, which is slow to import."""
    values = sorted(values)
    middle = len(values) // 2
    return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    minutes: dict[str, list[float]] = {name: [] for name in simulation.warehouses}
    for shipment in simulation.shipments:
        minutes[shipment.warehouse].append((shipment.arrival - shipment.order.time) / MINUTE)
    kinds = (*CHANGE_KINDS, "shipment")
    units = {kind: dict.fromkeys(simulation.warehouses, 0) for kind in kinds}
    for _, kind, warehouse_id, _, quantity in simulation.movements:
        units[kind][warehouse_id] += quantity
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{kind} {units[kind][warehouse_id]:+}" for kind in kinds)
        typical = f"{median(minutes[warehouse_id]):.0f} min" if minutes[warehouse_id] else "-"
        lines.append(f"  {warehouse_id}: {len(minutes[warehouse_id])} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[tuple[datetime, str, str, str, int]]) -> list[str]:
    units: Counter[datetime] = Counter()
    # The movements are in the order of time, so that the hour rarely changes.
    first = last = datetime.min.replace(tzinfo=UTC)
    total = 0
    for time, _, _, _, quantity in movements:
        if not first <= time <= last:
            if total:
                units[first] += total
            first = time.replace(minute=0, second=0, microsecond=0)
            last = time.replace(minute=59, second=59, microsecond=999_999)
            units[first] += 0  # an hour counts even if all its movements are of 0 units
            total = 0
        total += abs(quantity)
    if total:
        units[first] += total
    busiest = sorted(units.items(), key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {n} units" for hour, n in busiest)]


def main() -> None:
    gc.disable()  # there are hardly any cycles, and looking for them takes long
    folder = sys.argv[1]
    simulation = Simulation(read_warehouses(folder))
    events, malformed = read_events(f"{folder}/events.jsonl", simulation.warehouses)
    handle = simulation.handle
    for event in events:
        handle(event)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report))
    sys.stdout.flush()
    os._exit(0)  # without freeing all the objects one by one


if __name__ == "__main__":
    main()

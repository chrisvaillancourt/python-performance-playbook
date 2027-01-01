"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: several processes parse the events and calculate the distances, and the main
process replays the events. Inside the program a time is the number of microseconds since 1970,
because integers are faster than datetimes, and can be sent to another process with marshal.
"""

import csv
import gc
import json
import marshal
import os
import sys
from bisect import bisect_left
from collections import Counter, namedtuple
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)
SECOND = 1_000_000  # in microseconds, like all times and durations that are integers
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
LONG_AGO = -(10**18)  # before every datetime
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10

# The share of the events that each process parses. The first is the main process, which gets less
# because it also reads the stock and receives what the others have parsed.
SHARES = (0.19, 0.27, 0.27, 0.27)
MIN_BYTES_TO_SPLIT = 500_000  # smaller files are parsed faster by one process

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange

# Calling this directly skips the slower constructors of the named tuples below.
new_tuple = tuple.__new__


def to_microseconds(time: datetime) -> int:
    return (time - EPOCH) // MICROSECOND


# promise: from the order to its arrival
# patience: how long an order waits for missing units
# km_per_backlog_minute: how much farther we drive to avoid a minute of backlog
# units_left: units of each product that such an order must leave in the warehouse
Service = namedtuple("Service", "promise patience km_per_backlog_minute units_left")
EXPRESS = Service(8 * HOUR, 30 * MINUTE, 2.0, 0)
STANDARD = Service(24 * HOUR, 90 * MINUTE, 0.5, 2)


class Order(
    namedtuple("Order", "id placed_at customer place service lines nearest distances")
):
    """An order, with the quantity of each product in `lines`.

    `nearest` has the ids of the warehouses by their distance, and `distances` the km to them.
    Both are None until they are needed if the order doesn't come from read_events.
    """

    __slots__ = ()

    def __new__(cls, id, time: datetime, customer, place: Place, service: Service, lines):
        placed_at = to_microseconds(time)
        return new_tuple(cls, (id, placed_at, customer, place, service, lines, None, None))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Order) and self[:6] == other[:6]

    __hash__ = None


class StockChange(namedtuple("StockChange", "booked_at kind warehouse sku quantity")):
    __slots__ = ()

    def __new__(cls, time: datetime, kind: str, warehouse: str, sku: str, quantity: int):
        return new_tuple(cls, (to_microseconds(time), kind, warehouse, sku, quantity))


class Shipment(namedtuple("Shipment", "order warehouse arrives_at overdue")):
    """A shipped order. `overdue` is negative if it arrives early."""

    __slots__ = ()

    @property
    def arrival(self) -> datetime:
        return EPOCH + self.arrives_at * MICROSECOND

    @property
    def delay(self) -> timedelta:
        return self.overdue * MICROSECOND


class Reservation:
    """An order that waits in a warehouse, and the units that are reserved for it."""

    __slots__ = ("held", "missing", "order")

    def __init__(self, order: Order) -> None:
        self.order = order
        # In the order in which the products were first reserved, because that is the order in which
        # they are given to other orders if the reservation ends.
        self.held: dict[str, int] = {}
        self.missing = sum(order.lines.values())


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: Counter[str] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.busy_until = LONG_AGO
        self.unreserved: dict[str, int] = dict(stock or {})
        self.reserved: Counter[str] = Counter()
        self.waiting: dict[str, Reservation] = {}  # by the id of the order, the oldest first
        self.waiting_for: dict[str, dict[str, Reservation]] = {}  # the same for each product

    @property
    def stock(self) -> Counter[str]:
        """All units in the warehouse, also the reserved ones."""
        stock = Counter(self.unreserved)
        stock.update(self.reserved)
        return stock

    def count_fillable(self, order: Order) -> int:
        unreserved, units_left = self.unreserved, order.service.units_left
        return sum(
            min(quantity, max(0, unreserved.get(sku, 0) - units_left))
            for sku, quantity in order.lines.items()
        )

    def add_waiting(self, order: Order) -> None:
        reservation = self.waiting[order.id] = Reservation(order)
        for sku in order.lines:
            self.waiting_for.setdefault(sku, {})[order.id] = reservation

    def remove_waiting(self, order_id: str) -> Reservation | None:
        """Remove an order if it still waits, and free its units."""
        reservation = self.waiting.pop(order_id, None)
        if reservation is not None:
            for sku in reservation.order.lines:
                del self.waiting_for[sku][order_id]
            for sku, quantity in reservation.held.items():
                self.reserved[sku] -= quantity
                self.unreserved[sku] += quantity
        return reservation


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1, lambda1, phi2, lambda2 = map(radians, (*start, *end))
    half_phi, half_lambda = (phi2 - phi1) / 2, (lambda2 - lambda1) / 2
    a = sin(half_phi) ** 2 + cos(phi1) * cos(phi2) * sin(half_lambda) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def find_nearest(
    place: Place, warehouses: dict[str, Warehouse]
) -> tuple[tuple[str, ...], tuple[float, ...]]:
    """Return the ids of the warehouses by their distance, and the distances in the same order."""
    ranking = sorted([(distance_km(w.place, place), w.id) for w in warehouses.values()])
    return tuple([id for _, id in ranking]), tuple([distance for distance, _ in ranking])


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.order_ids: set[str] = set()
        # Plain tuples with the fields of a StockChange, by time. They are equal to a StockChange.
        self.movements: list[tuple[int, str, str, str, int]] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[int, str, str]] = []

    def handle(self, event: Event) -> None:
        if type(event) is StockChange:
            if self.expirations and self.expirations[0][0] <= event.booked_at:
                self.expire_reservations(event.booked_at)
            self.change_stock(event)
            return
        order_id, now = event.id, event.placed_at
        if self.expirations and self.expirations[0][0] <= now:
            self.expire_reservations(now)
        if order_id not in self.order_ids:
            self.order_ids.add(order_id)
            if event.nearest is None:
                nearest, distances = find_nearest(event.place, self.warehouses)
                event = event._replace(nearest=nearest, distances=distances)
            if not self.ship_from_best(event, now):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: int) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had.

        The cost is at least the distance. So we start with the nearest warehouse, and stop when
        the next one is farther away than the best cost. Costs count as equal if they are the same
        after rounding, but rounding is slow, and only matters if they differ by less than 0.002.
        """
        _, _, _, _, service, lines, nearest, distances = order
        _, _, km_per_backlog_minute, units_left = service
        warehouses = self.warehouses
        best = None
        best_cost = best_distance = 0.0
        for warehouse_id, distance in zip(nearest, distances):
            if best is not None and distance > best_cost + 0.002:
                break
            warehouse = warehouses[warehouse_id]
            unreserved = warehouse.unreserved
            for sku, quantity in lines.items():
                if unreserved.get(sku, 0) - quantity < units_left:
                    break
            else:  # it has everything
                cost = distance
                if warehouse.busy_until > now:
                    cost += (warehouse.busy_until - now) / MINUTE * km_per_backlog_minute
                if (
                    best is None
                    or cost < best_cost - 0.002
                    or cost < best_cost + 0.002
                    and (round(cost, 3), warehouse_id) < (round(best_cost, 3), best.id)
                ):
                    best, best_cost, best_distance = warehouse, cost, distance
        if best is None:
            return False
        self.ship(order, best, best_distance, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, distance: float, now: int) -> None:
        _, placed_at, _, _, service, lines, _, _ = order
        warehouse_id, unreserved = warehouse.id, warehouse.unreserved
        for sku, quantity in lines.items():
            unreserved[sku] -= quantity
            self.movements.append((now, "shipment", warehouse_id, sku, -quantity))
        start = warehouse.busy_until
        if start < now:
            start = now
        ready = start + warehouse.seconds_per_line * len(lines) * SECOND
        warehouse.busy_until = ready
        arrives_at = ready + round(distance / TRUCK_KM_PER_HOUR * 60) * MINUTE
        overdue = arrives_at - placed_at - service.promise
        self.shipments.append(new_tuple(Shipment, (order, warehouse_id, arrives_at, overdue)))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, service = order.placed_at, order.service
        ranking = []
        for warehouse_id, distance in zip(order.nearest, order.distances):
            warehouse = self.warehouses[warehouse_id]
            backlog = max(warehouse.busy_until - now, 0) / MINUTE
            cost = round(distance + backlog * service.km_per_backlog_minute, 3)
            ranking.append((-warehouse.count_fillable(order), cost, warehouse_id))
        warehouse_id = min(ranking)[2]
        warehouse = self.warehouses[warehouse_id]
        warehouse.add_waiting(order)
        heappush(self.expirations, (now + service.patience, order.id, warehouse_id))
        for sku in order.lines:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: int) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        reservations = warehouse.waiting_for.get(sku)
        if not reservations:
            return
        for reservation in list(reservations.values()):
            order, held = reservation.order, reservation.held
            available = warehouse.unreserved.get(sku, 0) - order.service.units_left
            held_before = held.get(sku, 0)
            quantity = min(order.lines[sku] - held_before, available)
            if quantity > 0:
                held[sku] = held_before + quantity
                warehouse.reserved[sku] += quantity
                warehouse.unreserved[sku] -= quantity
                reservation.missing -= quantity
                if not reservation.missing:
                    warehouse.remove_waiting(order.id)
                    distance = order.distances[order.nearest.index(warehouse.id)]
                    self.ship(order, warehouse, distance, now)

    def expire_reservations(self, now: int) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            reservation = warehouse.remove_waiting(order_id)
            if reservation is not None:
                if not self.ship_from_best(reservation.order, expiration):
                    self.canceled.append(reservation.order)
                for sku in reservation.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        now, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        unreserved = warehouse.unreserved.get(sku, 0)
        quantity = max(quantity, -unreserved)
        warehouse.unreserved[sku] = unreserved + quantity
        self.movements.append((now, kind, warehouse_id, sku, quantity))
        self.serve_waiting(warehouse, sku, now)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


def read_lines(path: str | os.PathLike[str], start: int, end: int) -> list[str]:
    """Return the lines that begin in this part of a file."""
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            file.readline()  # the rest of a line that belongs to the part before
            start = file.tell()
        data = file.read(end - start) if start < end else b""
        if data and not data.endswith(b"\n"):
            data += file.readline()
    text = data.decode("utf-8")
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if not lines[-1]:
        lines.pop()  # what follows the last line break isn't a line
    return lines


def parse_events(lines: list[str], warehouses: dict[str, Warehouse]) -> tuple[list[tuple], int]:
    """Return the events as plain tuples by time, and the number of malformed lines.

    The tuples have the fields of an Order or a StockChange, but orders have a bool for express
    in place of the service: marshal can't send instances of classes to another process.
    """
    # json.loads does the same, but takes longer before it calls this function written in C.
    scan = json.JSONDecoder().scan_once
    find_time = parse_time
    records: list[tuple] = []
    malformed = 0
    # Equal values share one object, so that they are sent only once.
    skus: dict[str, str] = {}
    rankings: dict[tuple[str, ...], tuple[str, ...]] = {}
    places: dict[Place, tuple] = {}
    for line in lines:
        try:
            try:
                record, end = scan(line, 0)
            except StopIteration:
                end = -1
            if end != len(line):  # there is white space around the record, or an error
                record = json.loads(line)
            kind = record["type"]
            if kind == "order":
                quantities: dict[str, int] = {}
                for row in record["lines"]:
                    sku = row["sku"]
                    sku = skus.setdefault(sku, sku)
                    quantities[sku] = quantities.get(sku, 0) + int(row["quantity"])
                order_id = record["id"]
                if not order_id or not quantities or min(quantities.values()) <= 0:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                placed_at = (find_time(record["time"]) - EPOCH) // MICROSECOND
                customer = record.get("customer") or "(unknown)"
                place = float(record["latitude"]), float(record["longitude"])
                known = places.get(place)
                if known is None:
                    nearest, distances = find_nearest(place, warehouses)
                    known = place, rankings.setdefault(nearest, nearest), distances
                    places[place] = known
                place, nearest, distances = known
                express = bool(record.get("express"))
                records.append(
                    (order_id, placed_at, customer, place, express, quantities, nearest, distances)
                )
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                booked_at = (find_time(record["time"]) - EPOCH) // MICROSECOND
                records.append((booked_at, kind, warehouse, record["sku"], quantity))
        except (KeyError, TypeError, ValueError):
            malformed += 1
    records.sort(key=get_time)
    return records, malformed


def get_time(record: tuple) -> int:
    return record[1] if len(record) == 8 else record[0]


def start_parser(
    path: str | os.PathLike[str], start: int, end: int, warehouses: dict[str, Warehouse]
) -> tuple[int, int]:
    """Parse a part of the events in a new process, and return its id and a pipe to read from."""
    reader, writer = os.pipe()
    process_id = os.fork()
    if process_id:
        os.close(writer)
        return process_id, reader
    try:  # from here on in the new process, which must never return to the caller
        with open(writer, "wb", buffering=0) as pipe:
            data = memoryview(marshal.dumps(parse_events(read_lines(path, start, end), warehouses)))
            while data:
                data = data[pipe.write(data) :]
    except BaseException:
        os._exit(1)
    os._exit(0)


def read_events(
    path: str | os.PathLike[str], warehouses: dict[str, Warehouse], read_stock=lambda: None
) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines.

    `read_stock` is called while the other processes are parsing.
    """
    size = os.path.getsize(path)
    shares = SHARES if size >= MIN_BYTES_TO_SPLIT and hasattr(os, "fork") else (1.0,)
    bounds = [0]
    for share in shares[:-1]:
        bounds.append(bounds[-1] + int(size * share))
    parts = list(zip(bounds, [*bounds[1:], size]))
    parsers = [start_parser(path, *part, warehouses) for part in parts[1:]]
    read_stock()
    records, malformed = parse_events(read_lines(path, *parts[0]), warehouses)
    for part, (process_id, reader) in zip(parts[1:], parsers):
        with open(reader, "rb") as pipe:
            data = pipe.read()
        if os.waitpid(process_id, 0)[1]:  # it failed: this raises the error again, or helps
            more_records, more_malformed = parse_events(read_lines(path, *part), warehouses)
        else:
            more_records, more_malformed = marshal.loads(data)
        records += more_records
        malformed += more_malformed

    events: list[Event] = []
    for record in records:
        if len(record) == 5:
            events.append(new_tuple(StockChange, record))
        else:
            id, placed_at, customer, place, express, lines, nearest, distances = record
            service = EXPRESS if express else STANDARD
            fields = (id, placed_at, customer, place, service, lines, nearest, distances)
            events.append(new_tuple(Order, fields))
    # Each part is sorted already, which makes this fast.
    events.sort(key=get_time)
    return events, malformed


def read_rows(path: str, *names: str) -> list[list[str | None]]:
    """Return these columns of a CSV file, with None where a row is too short."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = csv.reader(file)
        header = next(filter(None, rows), [])
        columns = {name: index for index, name in enumerate(header)}
        result = []
        for row in rows:
            if row:
                if len(row) < len(header):
                    row += [None] * (len(header) - len(row))
                result.append([row[columns[name]] for name in names])
    return result


def read_warehouse_list(folder: str | os.PathLike[str]) -> dict[str, Warehouse]:
    """Return the warehouses without their stock."""
    return {
        id: Warehouse(id, (float(latitude), float(longitude)), int(seconds_per_line))
        for id, latitude, longitude, seconds_per_line in read_rows(
            os.path.join(folder, "warehouses.csv"),
            *("id", "latitude", "longitude", "seconds_per_line"),
        )
    }


def read_stock(folder: str | os.PathLike[str], warehouses: dict[str, Warehouse]) -> None:
    """Add the stock at the start of the day to the warehouses."""
    path = os.path.join(folder, "stock.csv")
    for warehouse, sku, quantity in read_rows(path, "warehouse", "sku", "quantity"):
        if warehouse in warehouses and quantity and quantity.isdecimal():
            stock = warehouses[warehouse].unreserved
            stock[sku] = stock.get(sku, 0) + int(quantity)


def read_warehouses(folder: str | os.PathLike[str]) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses = read_warehouse_list(folder)
    read_stock(folder, warehouses)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    late = [shipment for shipment in simulation.shipments if shipment.overdue > 0]
    late.sort(key=lambda shipment: (-shipment.overdue, shipment.order.id))
    waiting = sum(len(warehouse.waiting) for warehouse in simulation.warehouses.values())
    lines = [
        f"Orders: {len(simulation.shipments)} shipped, {len(late)} of them late, "
        f"{len(simulation.canceled)} canceled, {waiting} still waiting",
        "Late orders",
    ]
    for shipment in late[:ROWS_SHOWN]:
        order, minutes = shipment.order, shipment.overdue // MINUTE
        lines.append(f"  {order.id} | {order.customer} | {shipment.warehouse} | {minutes} min late")
    return lines


def median_minutes(durations: list[int]) -> float:
    """Return what statistics.median does, which takes long to import."""
    durations.sort()
    middle = len(durations) // 2
    if len(durations) % 2:
        return durations[middle] / MINUTE
    return (durations[middle - 1] / MINUTE + durations[middle] / MINUTE) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    durations: dict[str, list[int]] = {id: [] for id in simulation.warehouses}
    for order, warehouse_id, arrives_at, _ in simulation.shipments:
        durations[warehouse_id].append(arrives_at - order[1])
    units = {id: dict.fromkeys((*CHANGE_KINDS, "shipment"), 0) for id in simulation.warehouses}
    for _, kind, warehouse_id, _, quantity in simulation.movements:
        units[warehouse_id][kind] += quantity
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{kind} {n:+}" for kind, n in units[warehouse_id].items())
        times = durations[warehouse_id]
        typical = f"{median_minutes(times):.0f} min" if times else "-"
        lines.append(f"  {warehouse_id}: {len(times)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[tuple[int, str, str, str, int]]) -> list[str]:
    """Describe the busiest hours. The movements must be in the order of their time."""
    times = [movement[0] for movement in movements]
    quantities = [movement[4] for movement in movements]
    units: list[tuple[int, int]] = []
    start = 0
    while start < len(times):
        hour = times[start] // HOUR
        end = bisect_left(times, (hour + 1) * HOUR, start)
        units.append((-sum(map(abs, quantities[start:end])), hour))
        start = end
    return [
        "Busiest hours",
        *(
            f"  {EPOCH + timedelta(hours=hour):%Y-%m-%d %H:%M}: {-n} units"
            for n, hour in sorted(units)[:ROWS_SHOWN]
        ),
    ]


def main() -> None:
    gc.disable()  # the program makes many objects, but hardly any cycles, and ends soon
    folder = sys.argv[1]
    warehouses = read_warehouse_list(folder)
    events, malformed = read_events(
        os.path.join(folder, "events.jsonl"), warehouses, lambda: read_stock(folder, warehouses)
    )
    simulation = Simulation(warehouses)
    for event in events:
        simulation.handle(event)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # skips freeing every object, which takes a while


if __name__ == "__main__":
    main()

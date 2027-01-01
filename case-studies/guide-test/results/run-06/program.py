"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: other processes parse the events and calculate the distances. The main process
replays the events while the others are still parsing, see replay_while_reading. Inside the program a time is the number of microseconds since 1970,
because integers are faster than datetimes, and can be sent to another process with marshal.
"""

import csv
import fcntl
import gc
import marshal
import os
import sys
from _json import make_scanner  # written in C, and faster to import than all of json
from bisect import bisect_left
from collections import Counter, namedtuple
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from math import asin, cos, radians, sin, sqrt
from operator import itemgetter
from types import SimpleNamespace

lazy import json
lazy from collections.abc import Iterator
lazy from typing import BinaryIO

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

PARSERS = 3  # processes that parse events, next to the main process that replays them
BLOCK_BYTES = 300_000  # how much of the events is parsed and sent at once
PIPE_BYTES = 1 << 20  # the most that Linux allows: then a parser rarely waits for the main process
MAX_LAG = 30 * MINUTE  # events that are written later than this after others need a second replay

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange

# json.loads calls the same function after some other work. These are its default options.
scan_json = make_scanner(
    SimpleNamespace(
        strict=True,
        object_hook=None,
        object_pairs_hook=None,
        array_hook=None,
        parse_float=float,
        parse_int=int,
        parse_constant=float,
    )
)

# Calling this directly skips the slower constructors of the named tuples below.
new_tuple = tuple.__new__


def to_microseconds(time: datetime) -> int:
    return (time - EPOCH) // MICROSECOND


# The rules for one kind of shipping are plain tuples, because marshal can't send instances of
# other classes to another process. Their fields are:
# promise: from the order to its arrival
# patience: how long an order waits for missing units
# km_per_backlog_minute: how much farther we drive to avoid a minute of backlog
# units_left: units of each product that such an order must leave in the warehouse
type Service = tuple[int, int, float, int]
EXPRESS: Service = (8 * HOUR, 30 * MINUTE, 2.0, 0)
STANDARD: Service = (24 * HOUR, 90 * MINUTE, 0.5, 2)


class Order(
    namedtuple("Order", "placed_at id customer place service lines nearest distances")
):
    """An order, with a pair of product and quantity for each different product in `lines`.

    `nearest` has the ids of the warehouses by their distance, and `distances` the km to them.
    Both are None until they are needed if the order doesn't come from read_events.
    """

    __slots__ = ()

    def __new__(cls, id, time: datetime, customer, place: Place, service: Service, lines):
        fields = (to_microseconds(time), id, customer, place, service, (*lines.items(),))
        return new_tuple(cls, (*fields, None, None))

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
        self.missing = sum([quantity for _, quantity in order.lines])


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
        self.durations: list[int] = []  # from the order to the arrival, for each order that was shipped from here
        self.moved = dict.fromkeys((*CHANGE_KINDS, "shipment"), 0)  # units of each kind
        self.waiting: dict[str, Reservation] = {}  # by the id of the order, the oldest first
        self.waiting_for: dict[str, dict[str, Reservation]] = {}  # the same for each product

    @property
    def stock(self) -> Counter[str]:
        """All units in the warehouse, also the reserved ones."""
        stock = Counter(self.unreserved)
        stock.update(self.reserved)
        return stock

    def add_waiting(self, order: Order) -> None:
        reservation = self.waiting[order.id] = Reservation(order)
        for sku, _ in order.lines:
            self.waiting_for.setdefault(sku, {})[order.id] = reservation

    def remove_waiting(self, order_id: str) -> Reservation | None:
        """Remove an order if it still waits, and free its units."""
        reservation = self.waiting.pop(order_id, None)
        if reservation is not None:
            for sku, _ in reservation.order.lines:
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


def prepare_angles(warehouses: dict[str, Warehouse]) -> list[tuple[str, float, float, float]]:
    """Return what find_nearest needs to know about the warehouses."""
    angles = []
    for warehouse in warehouses.values():
        phi, lambda_ = map(radians, warehouse.place)
        angles.append((warehouse.id, phi, lambda_, cos(phi)))
    return angles


def find_nearest(
    place: Place, angles: list[tuple[str, float, float, float]]
) -> tuple[tuple[str, ...], tuple[float, ...]]:
    """Return the ids of the warehouses by their distance, and the distances in the same order.

    The formula is that of distance_km, written out because it runs for every place and warehouse.
    """
    phi2, lambda2 = radians(place[0]), radians(place[1])
    cos_phi2 = cos(phi2)
    ranking = [
        (
            2
            * EARTH_RADIUS_KM
            * asin(
                sqrt(
                    sin((phi2 - phi1) / 2) ** 2
                    + cos_phi1 * cos_phi2 * sin((lambda2 - lambda1) / 2) ** 2
                )
            ),
            id,
        )
        for id, phi1, lambda1, cos_phi1 in angles
    ]
    ranking.sort()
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
                nearest, distances = find_nearest(event.place, prepare_angles(self.warehouses))
                event = event._replace(nearest=nearest, distances=distances)
            if not self.ship_from_best(event, now):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: int) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had.

        The cost is at least the distance. So we start with the nearest warehouse, and stop when
        the next one is farther away than the best cost. Costs count as equal if they are the same
        after rounding, but rounding is slow, and only matters if they differ by less than 0.002.
        """
        _, _, _, _, (_, _, km_per_backlog_minute, units_left), lines, nearest, distances = order
        warehouses = self.warehouses
        best = None
        best_cost = best_distance = 0.0
        for warehouse_id, distance in zip(nearest, distances):
            if best is not None and distance > best_cost + 0.002:
                break
            warehouse = warehouses[warehouse_id]
            unreserved = warehouse.unreserved
            for sku, quantity in lines:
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
        placed_at, _, _, _, (promise, _, _, _), lines, _, _ = order
        warehouse_id, unreserved = warehouse.id, warehouse.unreserved
        units = 0
        for sku, quantity in lines:
            unreserved[sku] -= quantity
            units += quantity
            self.movements.append((now, "shipment", warehouse_id, sku, -quantity))
        warehouse.moved["shipment"] -= units
        start = warehouse.busy_until
        if start < now:
            start = now
        ready = start + warehouse.seconds_per_line * len(lines) * SECOND
        warehouse.busy_until = ready
        arrives_at = ready + round(distance / TRUCK_KM_PER_HOUR * 60) * MINUTE
        duration = arrives_at - placed_at
        warehouse.durations.append(duration)
        overdue = duration - promise
        self.shipments.append(new_tuple(Shipment, (order, warehouse_id, arrives_at, overdue)))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, lines = order.placed_at, order.lines
        _, patience, km_per_backlog_minute, units_left = order.service
        most = -1
        ranking: list[tuple[float, str]] = []  # cost and id of those that have the most units
        for warehouse_id, distance in zip(order.nearest, order.distances):
            warehouse = self.warehouses[warehouse_id]
            unreserved = warehouse.unreserved
            fillable = 0
            for sku, quantity in lines:
                available = unreserved.get(sku, 0) - units_left
                if available > 0:
                    fillable += quantity if quantity < available else available
            if fillable >= most:
                if fillable > most:
                    most = fillable
                    ranking.clear()
                backlog = max(warehouse.busy_until - now, 0) / MINUTE
                cost = round(distance + backlog * km_per_backlog_minute, 3)
                ranking.append((cost, warehouse_id))
        warehouse_id = min(ranking)[1]
        warehouse = self.warehouses[warehouse_id]
        warehouse.add_waiting(order)
        heappush(self.expirations, (now + patience, order.id, warehouse_id))
        for sku, _ in lines:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: int) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        reservations = warehouse.waiting_for.get(sku)
        if not reservations:
            return
        for reservation in list(reservations.values()):
            order, held = reservation.order, reservation.held
            available = warehouse.unreserved.get(sku, 0) - order.service[3]
            held_before = held.get(sku, 0)
            quantity = min(dict(order.lines)[sku] - held_before, available)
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
        warehouse.moved[kind] += quantity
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


class EventParser:
    """Parses lines to plain tuples with the fields of an Order or a StockChange.

    They are neither, because marshal can't send instances of classes to another process.
    """

    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.angles = prepare_angles(warehouses)
        # Equal values share one object, so that they are calculated and sent only once.
        self.pairs: dict[tuple[str, int], tuple[str, int]] = {}
        self.rankings: dict[tuple[str, ...], tuple[str, ...]] = {}
        self.places: dict[Place, tuple] = {}

    def parse(self, lines: list[str]) -> tuple[list[tuple], int]:
        """Return the events by time, and the number of malformed lines."""
        find_time, warehouses, angles = parse_time, self.warehouses, self.angles
        pairs, rankings, places = self.pairs, self.rankings, self.places
        records: list[tuple] = []
        malformed = 0
        for line in lines:
            try:
                try:
                    record, end = scan_json(line, 0)
                except StopIteration:
                    end = -1
                if end != len(line):  # there is white space around the record, or an error
                    record = json.loads(line)
                kind = record["type"]
                if kind == "order":
                    quantities: dict[str, int] = {}
                    all_positive = True
                    for row in record["lines"]:
                        sku, quantity = row["sku"], row["quantity"]
                        if type(quantity) is not int:
                            quantity = int(quantity)
                        if quantity <= 0:
                            all_positive = False
                        if sku in quantities:
                            quantity += quantities[sku]
                        quantities[sku] = quantity
                    order_id = record["id"]
                    if not (order_id and quantities and (all_positive or min(quantities.values()) > 0)):
                        raise ValueError("an order needs an id, and a positive quantity of something")
                    placed_at = (find_time(record["time"]) - EPOCH) // MICROSECOND
                    customer = record.get("customer") or "(unknown)"
                    place = float(record["latitude"]), float(record["longitude"])
                    known = places.get(place)
                    if known is None:
                        nearest, distances = find_nearest(place, angles)
                        known = place, rankings.setdefault(nearest, nearest), distances
                        places[place] = known
                    place, nearest, distances = known
                    service = EXPRESS if record.get("express") else STANDARD
                    products = tuple([pairs.setdefault(pair, pair) for pair in quantities.items()])
                    records.append(
                        (placed_at, order_id, customer, place, service, products, nearest, distances)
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
        records.sort(key=itemgetter(0))
        return records, malformed


def start_parser(
    path: str | os.PathLike[str],
    parts: list[tuple[int, int]],
    warehouses: dict[str, Warehouse],
) -> tuple[int, BinaryIO]:
    """Parse parts of the events in a new process, and return its id and a pipe to read from."""
    reader, writer = os.pipe()
    process_id = os.fork()
    if process_id:
        os.close(writer)
        return process_id, open(reader, "rb")
    try:  # from here on in the new process, which must never return to the caller
        os.close(reader)
        try:
            fcntl.fcntl(writer, fcntl.F_SETPIPE_SZ, PIPE_BYTES)
        except OSError:
            pass  # the limit is lower here, and the pipe works anyway
        parser = EventParser(warehouses)
        with open(writer, "wb") as pipe:
            for part in parts:
                data = marshal.dumps(parser.parse(read_lines(path, *part)))
                pipe.write(len(data).to_bytes(8))
                pipe.write(data)
                pipe.flush()
    except BaseException:
        os._exit(1)
    os._exit(0)


def read_blocks(
    path: str | os.PathLike[str], warehouses: dict[str, Warehouse]
) -> Iterator[tuple[list[tuple], int]]:
    """Return an iterator over the blocks of the file, as EventParser.parse returns them.

    The other processes start at once, and not only when the first block is needed.
    """
    size = os.path.getsize(path)
    parts = [(start, min(start + BLOCK_BYTES, size)) for start in range(0, size, BLOCK_BYTES)]
    if len(parts) < 2:  # not worth another process
        parser = EventParser(warehouses)
        return (parser.parse(read_lines(path, *part)) for part in parts)
    parsers = [
        start_parser(path, parts[number::PARSERS], warehouses)
        for number in range(min(PARSERS, len(parts)))
    ]
    return receive_blocks(parsers, len(parts))


def receive_blocks(
    parsers: list[tuple[int, BinaryIO]], count: int
) -> Iterator[tuple[list[tuple], int]]:
    """Yield the blocks that the processes send, in the order of the file."""
    try:
        for number in range(count):
            pipe = parsers[number % len(parsers)][1]
            length = int.from_bytes(pipe.read(8))
            if not length:
                raise ChildProcessError("a process that parses events has failed")
            yield marshal.loads(pipe.read(length))
    finally:
        for process_id, pipe in parsers:
            pipe.close()  # a process that is still writing stops with an error
            os.waitpid(process_id, 0)


def make_events(records: list[tuple]) -> list[Event]:
    return [new_tuple(StockChange if len(record) == 5 else Order, record) for record in records]


def read_events(
    path: str | os.PathLike[str], warehouses: dict[str, Warehouse]
) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    records: list[tuple] = []
    malformed = 0
    for block, malformed_in_block in read_blocks(path, warehouses):
        records += block
        malformed += malformed_in_block
    records.sort(key=itemgetter(0))
    return make_events(records), malformed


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
    """Return what statistics.median does for the minutes. Importing it takes long."""
    durations = sorted(durations)
    middle = len(durations) // 2
    if len(durations) % 2:
        return durations[middle] / MINUTE
    return (durations[middle - 1] / MINUTE + durations[middle] / MINUTE) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{kind} {units:+}" for kind, units in warehouse.moved.items())
        durations = warehouse.durations
        typical = f"{median_minutes(durations):.0f} min" if durations else "-"
        lines.append(f"  {warehouse_id}: {len(durations)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[tuple[int, str, str, str, int]]) -> list[str]:
    """Describe the busiest hours. The movements must be in the order of their time."""
    units: list[tuple[int, int]] = []
    start = 0
    while start < len(movements):
        hour = movements[start][0] // HOUR
        end = bisect_left(movements, (hour + 1) * HOUR, start, key=itemgetter(0))
        units.append((-sum([abs(movement[4]) for movement in movements[start:end]]), hour))
        start = end
    return [
        "Busiest hours",
        *(
            f"  {EPOCH + timedelta(hours=hour):%Y-%m-%d %H:%M}: {-n} units"
            for n, hour in sorted(units)[:ROWS_SHOWN]
        ),
    ]


def replay_while_reading(folder: str) -> tuple[Simulation, int, int] | None:
    """Return the simulation after all events, their number, and the number of malformed lines.

    The events are only roughly in the order of time. So we hold back the last ones until we have
    seen MAX_LAG more. If an event comes even later than that, the result is None.
    """
    warehouses = read_warehouse_list(folder)
    blocks = read_blocks(os.path.join(folder, "events.jsonl"), warehouses)
    read_stock(folder, warehouses)  # while the other processes are parsing
    simulation = Simulation(warehouses)
    count = malformed = 0
    held_back: list[tuple] = []
    replayed_until = LONG_AGO
    for records, malformed_in_block in blocks:
        count += len(records)
        malformed += malformed_in_block
        if not records:
            continue
        if records[0][0] < replayed_until:
            return None
        held_back += records
        held_back.sort(key=itemgetter(0))
        replayed_until = max(replayed_until, held_back[-1][0] - MAX_LAG)
        ready = bisect_left(held_back, replayed_until, key=itemgetter(0))
        for event in make_events(held_back[:ready]):
            simulation.handle(event)
        del held_back[:ready]
    for event in make_events(held_back):
        simulation.handle(event)
    return simulation, count, malformed


def replay_sorted(folder: str) -> tuple[Simulation, int, int]:
    """Do the same for events in any order: read all of them first."""
    simulation = Simulation(read_warehouses(folder))
    path = os.path.join(folder, "events.jsonl")
    events, malformed = read_events(path, simulation.warehouses)
    for event in events:
        simulation.handle(event)
    return simulation, len(events), malformed


def main() -> None:
    gc.disable()  # the program makes many objects, but hardly any cycles, and ends soon
    folder = sys.argv[1]
    simulation, count, malformed = replay_while_reading(folder) or replay_sorted(folder)
    report = [f"Events: {count}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # skips freeing every object, which takes a while


if __name__ == "__main__":
    main()

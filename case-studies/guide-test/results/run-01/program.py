"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: three processes parse blocks of the events (`read_blocks`), while the main
process replays what has arrived (`replay_while_reading`). An order looks at the nearest
warehouses first and stops as soon as no other one can be cheaper (`Simulation.ship_from_best`). `dataclasses`, `typing`, `pathlib`, `re` and the
modules that need them are avoided, because importing them takes longer than they would save.
"""

import gc
import marshal
import os
import sys
from _csv import reader as csv_reader  # the module csv only adds DictReader and dialects to it
from _json import make_scanner  # what json.loads uses, without the import of re
from bisect import bisect_left, bisect_right
from collections import Counter, namedtuple
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from fcntl import F_SETPIPE_SZ, fcntl
from heapq import heappop, heappush
from itertools import chain, pairwise, repeat
from math import asin, cos, inf, radians, sin, sqrt
from operator import attrgetter
from types import SimpleNamespace

lazy import json

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
MINUTE = timedelta(minutes=1)
NO_TIME = timedelta()
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
PARSERS = 3  # processes beside the main one
# The first blocks are small, so that the main process can start early.
FIRST_BLOCKS = (30_000,) * 3 + (50_000,) * 3 + (80_000,) * 6
BLOCK_BYTES = 200_000
MIN_BYTES_FOR_PARSERS = 200_000
PIPE_BYTES = 1 << 20  # the most that Linux allows by default

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange
# the distances to all warehouses in km, the nearest first, and infinity at the end;
# the ids of these warehouses
type Route = tuple[tuple[float, ...], tuple[str, ...]]

# The rules for one kind of shipping:
#   promise: timedelta            from the order to its arrival
#   patience: timedelta           how long an order waits for missing units
#   km_per_backlog_minute: float  how much farther we drive to avoid a minute of backlog
#   units_left: int               units of each product that must be left in the warehouse
Service = namedtuple("Service", "promise patience km_per_backlog_minute units_left")

EXPRESS = Service(timedelta(hours=8), timedelta(minutes=30), 2.0, 0)
STANDARD = Service(timedelta(hours=24), timedelta(minutes=90), 0.5, 2)
SERVICES = (STANDARD, EXPRESS)  # by the truth value of "express"

# id, time: datetime, customer: str, place: Place, service: Service, lines: units by SKU
Order = namedtuple("Order", "id time customer place service lines")
# time: datetime, kind: str, warehouse: its id, sku: str, quantity: int
StockChange = namedtuple("StockChange", "time kind warehouse sku quantity")
# order: Order, warehouse: its id, arrival: datetime, delay: timedelta, negative if early
Shipment = namedtuple("Shipment", "order warehouse arrival delay")

# new_tuple(Order, fields) makes an Order from one tuple, and is faster than Order(...).
new_tuple = tuple.__new__


class WaitingOrder:
    """An order that waits in a warehouse, and the units that are reserved for it."""

    __slots__ = ("order", "held", "missing")

    def __init__(self, order: Order) -> None:
        self.order = order
        self.held: dict[str, int] = {}
        self.missing = sum(order.lines.values())  # units that aren't reserved yet


class Warehouse:
    """A warehouse with its units, which are either free or reserved for a waiting order."""

    __slots__ = (
        "id", "place", "seconds_per_line", "busy_until", "free", "reserved", "waiting", "queues",
        "units_moved", "durations", "work_times",
    )  # fmt: skip

    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: dict[str, int] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.busy_until = datetime.min.replace(tzinfo=UTC)
        self.free: dict[str, int] = dict(stock or {})
        self.reserved: Counter[str] = Counter()
        self.waiting: dict[str, WaitingOrder] = {}  # by order id, the longest waiting first
        # The same for each product, only with the orders that still need units of it
        self.queues: dict[str, dict[str, WaitingOrder]] = {}
        self.durations: list[timedelta] = []  # from each order to its arrival
        self.work_times: dict[int, timedelta] = {}  # by the number of lines in an order
        self.units_moved = dict.fromkeys((*CHANGE_KINDS, "shipment"), 0)

    @property
    def stock(self) -> Counter[str]:
        stock = Counter(self.free)
        stock.update(self.reserved)
        return stock

    def count_fillable(self, order: Order) -> int:
        free, units_left = self.free, order.service.units_left
        fillable = 0
        for sku, quantity in order.lines.items():
            available = free.get(sku, 0) - units_left
            if available > 0:
                fillable += quantity if quantity < available else available
        return fillable

    def cost(self, km: float, service: Service, now: datetime) -> float:
        """Return the distance to the customer, with an extra for the work that is still open."""
        if self.busy_until > now:
            km += (self.busy_until - now) / MINUTE * service.km_per_backlog_minute
        return round(km, 3)


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1, phi2 = radians(start[0]), radians(end[0])
    half_lambda = (radians(end[1]) - radians(start[1])) / 2
    a = sin((phi2 - phi1) / 2) ** 2 + cos(phi1) * cos(phi2) * sin(half_lambda) ** 2
    # For opposite places, rounding can make it a little more than 1.
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a if a < 1 else 1.0))


def find_route(place: Place, warehouses: dict[str, Warehouse]) -> Route:
    nearest = sorted([(distance_km(w.place, place), w.id) for w in warehouses.values()])
    kms, warehouse_ids = zip(*nearest)
    return (*kms, inf), warehouse_ids


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.order_ids: set[str] = set()
        self.movements: list[tuple] = []  # fields of a StockChange, in the order of time
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[datetime, str, str]] = []
        self.routes: dict[Place, Route] = {}  # may be filled in advance
        self.drive_times: dict[int, timedelta] = {}  # by minutes

    def handle(self, event: Event) -> None:
        now = event.time
        if self.expirations and self.expirations[0][0] <= now:
            self.expire_reservations(now)
        if type(event) is StockChange:
            self.change_stock(event)
        elif (order_id := event.id) not in self.order_ids:
            self.order_ids.add(order_id)
            if not self.ship_from_best(event, now):
                self.reserve(event)

    def route_to(self, place: Place) -> Route:
        route = self.routes.get(place)
        if route is None:
            route = self.routes[place] = find_route(place, self.warehouses)
        return route

    def ship_from_best(self, order: Order, now: datetime) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        _, _, _, place, service, lines = order
        units_left = service.units_left
        km_per_second = service.km_per_backlog_minute / 60
        warehouses = self.warehouses
        best = None
        best_cost = best_km = 0.0
        kms, warehouse_ids = self.routes.get(place) or self.route_to(place)
        for position, warehouse_id in enumerate(warehouse_ids):
            warehouse = warehouses[warehouse_id]
            free = warehouse.free
            for sku, quantity in lines.items():
                if free.get(sku, 0) - units_left < quantity:
                    break
            else:
                km = kms[position]
                # This skips the exact cost, which is rounded and takes four times as long. It is
                # needed only if two warehouses are nearly the same.
                cost = km
                if warehouse.busy_until > now:
                    cost += (warehouse.busy_until - now).total_seconds() * km_per_second
                if (
                    best is None
                    or cost < best_cost - 0.002
                    or (
                        cost < best_cost + 0.002
                        and (warehouse.cost(km, service, now), warehouse_id)
                        < (best.cost(best_km, service, now), best.id)
                    )
                ):
                    best, best_cost, best_km = warehouse, cost, km
            if best is not None and kms[position + 1] > best_cost + 0.002:
                break  # The others are too far away.
        if best is None:
            return False
        self.ship(order, best, best_km, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, km: float, now: datetime) -> None:
        """Ship units that are free."""
        _, ordered, _, _, service, lines = order
        free, warehouse_id = warehouse.free, warehouse.id
        movements = self.movements
        units = 0
        for sku, quantity in lines.items():
            free[sku] -= quantity
            units += quantity
            # A plain tuple is made four times faster than a StockChange, and equal to it.
            movements.append((now, "shipment", warehouse_id, sku, -quantity))
        warehouse.units_moved["shipment"] -= units
        work = warehouse.work_times.get(len(lines))
        if work is None:
            work = timedelta(seconds=warehouse.seconds_per_line * len(lines))
            warehouse.work_times[len(lines)] = work
        start = warehouse.busy_until
        warehouse.busy_until = done = (start if start > now else now) + work
        minutes = round(km / TRUCK_KM_PER_HOUR * 60)
        drive = self.drive_times.get(minutes)
        if drive is None:
            drive = self.drive_times[minutes] = minutes * MINUTE
        arrival = done + drive
        duration = arrival - ordered
        warehouse.durations.append(duration)
        self.shipments.append(
            new_tuple(Shipment, (order, warehouse_id, arrival, duration - service.promise))
        )

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now = order.time
        kms, warehouse_ids = self.route_to(order.place)
        fillable = [self.warehouses[name].count_fillable(order) for name in warehouse_ids]
        most = max(fillable)
        _, warehouse_id = min(
            (self.warehouses[name].cost(km, order.service, now), name)
            for km, name, units in zip(kms, warehouse_ids, fillable)
            if units == most
        )
        warehouse = self.warehouses[warehouse_id]
        waiting = warehouse.waiting[order.id] = WaitingOrder(order)
        for sku in order.lines:
            warehouse.queues.setdefault(sku, {})[order.id] = waiting
        heappush(self.expirations, (now + order.service.patience, order.id, warehouse_id))
        for sku in order.lines:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: datetime) -> None:
        """Reserve free units of a product for the waiting orders, the oldest first."""
        queue = warehouse.queues.get(sku)
        if not queue:
            return
        free = warehouse.free
        for waiting in list(queue.values()):
            order = waiting.order
            held = waiting.held.get(sku, 0)
            missing = order.lines[sku] - held
            quantity = min(missing, free.get(sku, 0) - order.service.units_left)
            if quantity > 0:
                waiting.held[sku] = held + quantity
                waiting.missing -= quantity
                free[sku] -= quantity
                warehouse.reserved[sku] += quantity
                if quantity == missing:
                    del queue[order.id]
                if not waiting.missing:
                    del warehouse.waiting[order.id]
                    self.release(warehouse, waiting)
                    self.ship(order, warehouse, distance_km(warehouse.place, order.place), now)

    def release(self, warehouse: Warehouse, waiting: WaitingOrder) -> None:
        """Make the units that are reserved for an order free again."""
        for sku, quantity in waiting.held.items():
            warehouse.reserved[sku] -= quantity
            warehouse.free[sku] += quantity

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            waiting = warehouse.waiting.pop(order_id, None)
            if waiting is not None:
                for sku in waiting.order.lines:
                    warehouse.queues[sku].pop(order_id, None)
                self.release(warehouse, waiting)
                if not self.ship_from_best(waiting.order, expiration):
                    self.canceled.append(waiting.order)
                for sku in waiting.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        time, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        free = warehouse.free.get(sku, 0)
        if quantity < -free:
            quantity = -free
            change = StockChange(time, kind, warehouse_id, sku, quantity)
        warehouse.free[sku] = free + quantity
        warehouse.units_moved[kind] += quantity
        self.movements.append(change)
        if sku in warehouse.queues:
            self.serve_waiting(warehouse, sku, time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    if time.tzinfo is UTC:
        return time
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


# Calling the scanner at the start of a line saves json.loads the search for blanks around it.
scan_json = make_scanner(
    SimpleNamespace(
        strict=True, object_hook=None, object_pairs_hook=None, array_hook=None,
        parse_float=float, parse_int=int, parse_constant=float, memo={},
    )
)  # fmt: skip


def parse_json(line: str) -> object:
    try:
        record, end = scan_json(line, 0)
        if end == len(line):
            return record
    except StopIteration:
        pass
    return json.loads(line)  # There are blanks around the record, or it is broken.


def parse_lines(
    text: str, warehouses: dict[str, Warehouse], routes: dict[Place, Route]
) -> tuple[tuple, tuple, bytes, int, dict[Place, Route]]:
    """Parse lines of events, and return plain data that is quick to send to another process.

    The result has the columns of the orders, those of the stock changes, a byte for each event
    that is 1 for an order, the number of malformed lines, and the routes to places that weren't
    in `routes`, where they are added. The events are in the order of their time, which is a text
    that sorts like the time. Equal products and places are the same object, which marshal then
    writes only once.
    """
    rows: list[tuple] = []
    times: list[str] = []
    skus: dict[str, str] = {}
    places: dict[Place, Place] = {}
    customers: dict[str, str] = {}
    sequences: dict[tuple[str, ...], tuple[str, ...]] = {}  # of warehouses in routes
    new_routes: dict[Place, Route] = {}
    malformed = 0
    lines = text.split("\n")
    if not lines[-1]:
        lines.pop()  # what follows the last line break is no line
    for line in lines:
        try:
            record = parse_json(line)
            kind = record["type"]
            if kind == "order":
                units: dict[str, int] = {}
                for item in record["lines"]:
                    sku = item["sku"]
                    sku = skus.setdefault(sku, sku)
                    units[sku] = units.get(sku, 0) + int(item["quantity"])
                order_id = record["id"]
                if not order_id or not units or min(units.values()) <= 0:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                time = parse_time(record["time"]).isoformat()
                place = float(record["latitude"]), float(record["longitude"])
                place = places.setdefault(place, place)
                customer = record.get("customer") or "(unknown)"
                if type(customer) is str:
                    customer = customers.setdefault(customer, customer)
                rows.append((order_id, time, customer, place, bool(record.get("express")), units))
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                time = parse_time(record["time"]).isoformat()
                sku = record["sku"]
                rows.append((time, kind, warehouse, skus.setdefault(sku, sku), quantity))
            times.append(time)
        except (KeyError, TypeError, ValueError):
            malformed += 1
    for place in places:
        if place not in routes:
            kms, warehouse_ids = find_route(place, warehouses)
            route = kms, sequences.setdefault(warehouse_ids, warehouse_ids)
            routes[place] = new_routes[place] = route
    rows = [rows[i] for i in sorted(range(len(rows)), key=times.__getitem__)]
    orders = [row for row in rows if len(row) == len(Order._fields)]
    changes = [row for row in rows if len(row) == len(StockChange._fields)]
    is_order = bytes([len(row) == len(Order._fields) for row in rows])
    return tuple(zip(*orders)), tuple(zip(*changes)), is_order, malformed, new_routes


def build_events(orders: tuple, changes: tuple, is_order: bytes) -> list[Event]:
    """Turn the columns from `parse_lines` into events, with loops that run in C."""
    new_orders = new_changes = iter(())
    if orders:
        ids, times, customers, places, express, lines = orders
        times = map(datetime.fromisoformat, times)
        services = map(SERVICES.__getitem__, express)
        rows = zip(ids, times, customers, places, services, lines)
        new_orders = map(new_tuple, repeat(Order), rows)
    if changes:
        times, *others = changes
        rows = zip(map(datetime.fromisoformat, times), *others)
        new_changes = map(new_tuple, repeat(StockChange), rows)
    return list(map(next, map((new_changes, new_orders).__getitem__, is_order)))


def read_part(path: str, start: int, end: int) -> str:
    """Return the lines of a file that begin in this range of bytes."""
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            start += len(file.readline()) - 1
        data = file.read(max(0, end - start))
        if data and not data.endswith(b"\n"):
            data += file.readline()
    text = data.decode("utf-8")
    return text.replace("\r\n", "\n").replace("\r", "\n") if "\r" in text else text


def read_blocks(
    path: str, warehouses: dict[str, Warehouse], routes: dict[Place, Route]
) -> Iterator[tuple[list[Event], int]]:
    """Parse blocks of the file, and return the events of each and its number of malformed lines.

    The events of a block are in the order of their time. The routes to their places are added.
    The parsers start at once, and not when the first block is taken from the iterator.
    """
    size = os.path.getsize(path)
    bounds = [0]
    for block_bytes in chain(FIRST_BLOCKS, repeat(BLOCK_BYTES)):
        if bounds[-1] + block_bytes >= size:
            break
        bounds.append(bounds[-1] + block_bytes)
    blocks = list(pairwise([*bounds, size]))
    if size < MIN_BYTES_FOR_PARSERS:
        *columns, malformed, _ = parse_lines(read_part(path, 0, size), warehouses, routes)
        return iter([(build_events(*columns), malformed)])
    pipes = []
    for number in range(PARSERS):
        # A fork starts in about a millisecond. There are no threads that it could harm.
        receiver, sender = os.pipe()
        if not os.fork():
            status = 1
            try:
                os.close(receiver)
                fcntl(sender, F_SETPIPE_SZ, PIPE_BYTES)  # so that it rarely waits for the reader
                with open(sender, "wb") as pipe:
                    for start, end in blocks[number::PARSERS]:
                        text = read_part(path, start, end)
                        message = marshal.dumps(parse_lines(text, warehouses, routes))
                        pipe.write(len(message).to_bytes(8))
                        pipe.write(message)
                        pipe.flush()
                status = 0
            finally:
                os._exit(status)
        os.close(sender)
        pipes.append(open(receiver, "rb"))
    return receive_blocks(pipes, len(blocks), routes)


def receive_blocks(
    pipes: list, block_count: int, routes: dict[Place, Route]
) -> Iterator[tuple[list[Event], int]]:
    """Yield the blocks from the parsers, which take turns, and wait for their end."""
    try:
        for number in range(block_count):
            pipe = pipes[number % PARSERS]
            # marshal.load(pipe) would read each object separately, which is slow.
            message = pipe.read(int.from_bytes(pipe.read(8)))
            *columns, malformed, new_routes = marshal.loads(message)
            routes.update(new_routes)
            yield build_events(*columns), malformed
    finally:
        for pipe in pipes:
            pipe.close()  # A parser that is still writing ends with an error.
        for _ in pipes:
            os.wait()


def read_events(path: str, warehouses: dict[str, Warehouse]) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    events: list[Event] = []
    malformed = 0
    for more_events, more_malformed in read_blocks(path, warehouses, {}):
        events += more_events
        malformed += more_malformed
    events.sort(key=attrgetter("time"))  # Equal times stay in the order of the file.
    return events, malformed


def read_csv(path: str, *names: str) -> list[list[str | None]]:
    """Return the columns with these names. Fields that are missing in a row are None."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = [row for row in csv_reader(file) if row]
    header = rows.pop(0) if rows else []
    # If a name is repeated, the last column counts.
    positions = [len(header) - 1 - header[::-1].index(name) for name in names] if rows else []
    return [[row[i] if i < len(row) else None for i in positions] for row in rows]


def read_warehouses(
    folder: str, before_stock: Callable[[dict[str, Warehouse]], None] | None = None
) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day.

    `before_stock` is called when the warehouses are known, but not yet their stock.
    """
    warehouses: dict[str, Warehouse] = {}
    path = os.path.join(folder, "warehouses.csv")
    for name, *place, seconds in read_csv(path, "id", "latitude", "longitude", "seconds_per_line"):
        warehouses[name] = Warehouse(name, (float(place[0]), float(place[1])), int(seconds))
    if before_stock:
        before_stock(warehouses)
    path = os.path.join(folder, "stock.csv")
    for name, sku, quantity in read_csv(path, "warehouse", "sku", "quantity"):
        if quantity and quantity.isdecimal() and name in warehouses:
            free = warehouses[name].free
            free[sku] = free.get(sku, 0) + int(quantity)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    late = [shipment for shipment in simulation.shipments if shipment[3] > NO_TIME]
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


def median_minutes(durations: list[timedelta]) -> float:
    """Return the median, without sorting all durations if there are many."""
    left, right = (len(durations) - 1) // 2, len(durations) // 2  # the same if it is odd
    if len(durations) > 1000:
        # A sample shows between which values the median must be. Only these are sorted.
        sample = sorted(durations[::40])
        low, high = sample[len(sample) * 2 // 5], sample[len(sample) * 3 // 5]
        smaller = len([True for duration in durations if duration < low])
        middle = [duration for duration in durations if low <= duration <= high]
        if smaller <= left and right < smaller + len(middle):
            durations, left, right = middle, left - smaller, right - smaller
    durations = sorted(durations)
    return (durations[left] / MINUTE + durations[right] / MINUTE) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{kind} {units:+}" for kind, units in warehouse.units_moved.items())
        durations = warehouse.durations
        typical = f"{median_minutes(durations):.0f} min" if durations else "-"
        lines.append(f"  {warehouse_id}: {len(durations)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def start_of_hour(movement: tuple) -> datetime:
    return movement[0].replace(minute=0, second=0, microsecond=0)


def describe_hours(movements: list[tuple]) -> list[str]:
    """Describe the busiest hours of movements that are in the order of time."""
    quantities = [abs(movement[4]) for movement in movements]
    units: list[tuple[datetime, int]] = []
    start = 0
    while start < len(movements):
        hour = start_of_hour(movements[start])
        end = bisect_right(movements, hour, start, key=start_of_hour)
        units.append((hour, sum(quantities[start:end])))
        start = end
    busiest = sorted(units, key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {n} units" for hour, n in busiest)]


def replay_while_reading(folder: str) -> tuple[Simulation, int, int] | None:
    """Return the simulation and the numbers of events and malformed lines.

    The file is roughly in the order of time. So this guesses that no later block has an event
    before the first one of the current block, and replays what is older than that. If the guess
    was wrong, it returns None, and the events must be sorted before they are replayed.
    """
    routes: dict[Place, Route] = {}
    blocks: Iterator[tuple[list[Event], int]] = iter(())

    def start_parsers(warehouses: dict[str, Warehouse]) -> None:
        nonlocal blocks
        blocks = read_blocks(os.path.join(folder, "events.jsonl"), warehouses, routes)

    simulation = Simulation(read_warehouses(folder, before_stock=start_parsers))
    simulation.routes = routes
    event_count = malformed = 0
    pending: list[Event] = []  # in the order of time
    replayed_until = None
    for events, more_malformed in blocks:
        event_count += len(events)
        malformed += more_malformed
        if not events:
            continue
        first_time = events[0].time
        if replayed_until is not None and first_time < replayed_until:
            return None
        ready = bisect_left(pending, first_time, key=attrgetter("time"))
        for event in pending[:ready]:
            simulation.handle(event)
        replayed_until = first_time
        pending = pending[ready:] + events
        pending.sort(key=attrgetter("time"))  # Equal times stay in the order of the file.
    for event in pending:
        simulation.handle(event)
    return simulation, event_count, malformed


def replay_sorted(folder: str) -> tuple[Simulation, int, int]:
    """Do the same for events in any order."""
    simulation = Simulation(read_warehouses(folder))
    events, malformed = read_events(os.path.join(folder, "events.jsonl"), simulation.warehouses)
    for event in events:
        simulation.handle(event)
    return simulation, len(events), malformed


def main() -> None:
    gc.disable()  # There are no cycles worth collecting, and the program ends soon.
    folder = sys.argv[1]
    simulation, event_count, malformed = replay_while_reading(folder) or replay_sorted(folder)
    report = [f"Events: {event_count}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report))
    sys.stdout.flush()
    os._exit(0)  # Skip freeing some hundred thousand objects one by one.


if __name__ == "__main__":
    main()

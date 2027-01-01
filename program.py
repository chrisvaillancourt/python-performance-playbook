"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: blocks of events.jsonl are parsed in parallel by forked processes, which send
back columns of plain values. The simulation runs in one process, because each decision depends on
all the earlier ones. It avoids computing distances that can't matter, and only notes what it
decides. Other processes evaluate these notes for the report while it goes on.
"""

import csv
import gc
import heapq
import io
import marshal
import math
import os
import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from functools import partial
from itertools import pairwise
from operator import attrgetter, itemgetter

# Few inputs, if any, need these modules, and importing them takes milliseconds.
lazy import json
lazy from pathlib import Path
lazy from typing import Any

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
MINUTE = timedelta(minutes=1)
MICROSECOND = timedelta(microseconds=1)
NO_TIME = timedelta()
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
BLOCKS = 4  # as many as there are CPUs
SMALLEST_BLOCK = 200_000  # bytes for which it is worth starting a process
EVENTS_FOR_PROCESSES = 10_000  # so many that it is worth starting processes for the report
# The parts of the events after which another process starts to evaluate them. The last part is
# left to the main process, and the others are so large that they are finished at about that time.
SHARES = (0, 0.55, 0.9, 1)
# The simulation first estimates distances for cells of half a degree by half a degree. No place is
# farther than this from the center of its cell: half the diagonal is 39.4 km at the equator. The
# rest is a margin for rounding.
CELL_RADIUS_KM = 40.0
# Costs that differ by more than this also differ, in the same direction, when they are rounded.
ROUNDING_KM = 0.002
SLACK_KM = 2 * CELL_RADIUS_KM + ROUNDING_KM

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange


def record(name: str, fields: str) -> type:
    """Return a class of immutable records. Unlike with dataclasses, C code can create them."""
    from collections import namedtuple

    return namedtuple(name, fields, module=__name__)


# The rules for one kind of shipping:
# promise: the time from the order to its arrival
# patience: how long an order waits for missing units
# km_per_backlog_minute: how much farther we drive to avoid a minute of backlog
# units_left: units of each product that such an order must leave in the warehouse
Service = record("Service", "promise patience km_per_backlog_minute units_left")
EXPRESS = Service(timedelta(hours=8), timedelta(minutes=30), 2.0, 0)
STANDARD = Service(timedelta(hours=24), timedelta(minutes=90), 0.5, 2)

# lines: a dict from sku to quantity. Orders with the same lines may share it, so don't change it.
Order = record("Order", "id time customer place service lines")
StockChange = record("StockChange", "time kind warehouse sku quantity")
# delay: negative if the order arrives early
Shipment = record("Shipment", "order warehouse arrival delay")

# These make a record from one tuple of all its fields, in less time than a call of the class.
make_order = partial(tuple.__new__, Order)
make_stock_change = partial(tuple.__new__, StockChange)
make_shipment = partial(tuple.__new__, Shipment)


class WaitingOrder:
    __slots__ = ("held", "order")

    def __init__(self, order: Order) -> None:
        self.order = order
        self.held: dict[str, int] = {}  # units reserved while the order waits


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: Counter[str] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.time_per_line = timedelta(seconds=seconds_per_line)
        self.busy_until = datetime.min.replace(tzinfo=UTC)
        self.stock: Counter[str] = Counter() if stock is None else stock
        self.reserved: Counter[str] = Counter()
        self.waiting: dict[str, WaitingOrder] = {}  # by order id, the longest waiting first
        # The same by product, to find the orders that a delivery can help
        self.waiting_for: defaultdict[str, dict[str, WaitingOrder]] = defaultdict(dict)
        # The distance in km and the time to drive it, kept because customers order again
        self.routes: dict[Place, tuple[float, timedelta]] = {}

    def available(self, sku: str, service: Service) -> int:
        return max(0, self.stock[sku] - self.reserved[sku] - service.units_left)

    def count_fillable(self, order: Order) -> int:
        return sum([min(n, self.available(sku, order.service)) for sku, n in order.lines.items()])

    def add_route(self, place: Place) -> tuple[float, timedelta]:
        distance = distance_km(self.place, place)
        drive = round(distance / TRUCK_KM_PER_HOUR * 60) * MINUTE
        self.routes[place] = route = distance, drive
        return route

    def add_waiting(self, order: Order) -> None:
        self.waiting[order.id] = waiting = WaitingOrder(order)
        for sku in order.lines:
            self.waiting_for[sku][order.id] = waiting

    def remove_waiting(self, order_id: str) -> WaitingOrder | None:
        """Forget that the order waits, and free the units that it holds."""
        waiting = self.waiting.pop(order_id, None)
        if waiting is not None:
            for sku in waiting.order.lines:
                del self.waiting_for[sku][order_id]
            for sku, quantity in waiting.held.items():
                self.reserved[sku] -= quantity
        return waiting


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1, phi2 = math.radians(start[0]), math.radians(end[0])
    half_phi = (phi2 - phi1) / 2
    half_lambda = (math.radians(end[1]) - math.radians(start[1])) / 2
    a = math.sin(half_phi) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(half_lambda) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def rank_warehouses(
    latitude: float, longitude: float, warehouses: dict[str, Warehouse]
) -> list[tuple[float, Warehouse]]:
    """Return a lower bound of the distance to each warehouse, the nearest first.

    The bounds hold for all places in the cell of half a degree by half a degree that begins
    there, and the distance is at most 2 * CELL_RADIUS_KM more.
    """
    center = latitude + 0.25, longitude + 0.25
    ranking = [
        (distance_km(warehouse.place, center) - CELL_RADIUS_KM, warehouse)
        for warehouse in warehouses.values()
    ]
    return sorted(ranking, key=itemgetter(0))


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.order_ids: set[str] = set()
        # What was done, in order. Shipments are noted as order, warehouse, time of the decision and
        # time when the truck leaves. The properties below make the records from it, so that
        # this can be left to another process.
        self.history: list[StockChange | tuple[Order, Warehouse, datetime, datetime]] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[datetime, str, str]] = []
        self.rankings: dict[Place, list[tuple[float, Warehouse]]] = {}

    @property
    def shipments(self) -> list[Shipment]:
        return self.make_shipments(self.history)

    def make_shipments(self, history: list[Any]) -> list[Shipment]:
        """Return the shipments in a part of the history."""
        shipments = []
        for note in history:
            if type(note) is tuple:
                order, warehouse, _, departure = note
                place = order.place
                route = warehouse.routes.get(place) or warehouse.add_route(place)
                arrival = departure + route[1]
                delay = arrival - order.time - order.service.promise
                shipments.append(make_shipment((order, warehouse.id, arrival, delay)))
        return shipments

    @property
    def movements(self) -> list[StockChange | tuple[datetime, str, str, str, int]]:
        return self.make_movements(self.history)

    def make_movements(
        self, history: list[Any]
    ) -> list[StockChange | tuple[datetime, str, str, str, int]]:
        """Return the movements in a part of the history.

        Those of shipments are plain tuples with the fields of a StockChange, for speed.
        """
        movements = []
        for note in history:
            if type(note) is tuple:
                order, warehouse, time, _ = note
                warehouse_id = warehouse.id
                for sku, quantity in order.lines.items():
                    movements.append((time, "shipment", warehouse_id, sku, -quantity))
            else:
                movements.append(note)
        return movements

    def handle(self, event: Event) -> None:
        if self.expirations and self.expirations[0][0] <= event.time:
            self.expire_reservations(event.time)
        if type(event) is StockChange:
            self.change_stock(event)
        elif event.id not in self.order_ids:
            self.order_ids.add(event.id)
            if not self.ship_from_best(event, event.time):
                self.reserve(event)

    def find_cheapest(
        self, order: Order, now: datetime, candidates: list[Warehouse] | None = None
    ) -> Warehouse | None:
        """Return the warehouse with the lowest cost, then the lowest id.

        Without candidates, these are the warehouses that have everything. The cost is the distance
        to the customer, with an extra for the work that is still open, rounded to 3 decimals.
        """
        _, _, _, place, service, lines = order
        _, _, km_per_backlog_minute, units_left = service
        latitude, longitude = place
        cell = latitude // 0.5, longitude // 0.5
        ranking = self.rankings.get(cell)
        if ranking is None:
            ranking = rank_warehouses(cell[0] / 2, cell[1] / 2, self.warehouses)
            self.rankings[cell] = ranking
        # Most decisions are clear from the bounds of the costs, without the exact distances.
        best = None
        rivals = []  # all that may be the best, with the extra
        limit = math.inf  # A warehouse that costs more can't be the best.
        for lower_bound, warehouse in ranking:
            if lower_bound > limit:
                break  # The others are even farther away.
            extra = 0.0
            if warehouse.busy_until > now:
                extra = (warehouse.busy_until - now) / MINUTE * km_per_backlog_minute
                lower_bound += extra
                if lower_bound > limit:
                    continue
            if candidates is None:
                stock, reserved = warehouse.stock, warehouse.reserved
                for sku, quantity in lines.items():
                    if stock.get(sku, 0) - reserved.get(sku, 0) < quantity + units_left:
                        break
                else:
                    rivals.append((lower_bound, extra, warehouse))
                    if lower_bound + SLACK_KM < limit:
                        limit = lower_bound + SLACK_KM
            elif warehouse in candidates:
                rivals.append((lower_bound, extra, warehouse))
                limit = min(limit, lower_bound + SLACK_KM)
        if len(rivals) > 1:
            rivals = [rival for rival in rivals if rival[0] <= limit]
        if len(rivals) == 1:
            return rivals[0][2]
        lowest = None
        for _, extra, warehouse in rivals:
            route = warehouse.routes.get(place) or warehouse.add_route(place)
            cost = round(route[0] + extra, 3), warehouse.id
            if lowest is None or cost < lowest:
                best, lowest = warehouse, cost
        return best

    def ship_from_best(self, order: Order, now: datetime) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        warehouse = self.find_cheapest(order, now)
        if warehouse is None:
            return False
        self.ship(order, warehouse, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, now: datetime) -> None:
        stock, lines = warehouse.stock, order.lines
        for sku, quantity in lines.items():
            stock[sku] -= quantity
        start = warehouse.busy_until
        departure = (start if start > now else now) + warehouse.time_per_line * len(lines)
        warehouse.busy_until = departure
        self.history.append((order, warehouse, now, departure))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        fillable = [(w.count_fillable(order), w) for w in self.warehouses.values()]
        most = max([units for units, _ in fillable])
        candidates = [warehouse for units, warehouse in fillable if units == most]
        warehouse = self.find_cheapest(order, order.time, candidates)
        warehouse.add_waiting(order)
        expiration = order.time + order.service.patience
        heapq.heappush(self.expirations, (expiration, order.id, warehouse.id))
        for sku in order.lines:
            self.serve_waiting(warehouse, sku, order.time)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: datetime) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        if not warehouse.waiting_for.get(sku):
            return
        for waiting in list(warehouse.waiting_for[sku].values()):
            order, held = waiting.order, waiting.held
            missing = order.lines[sku] - held.get(sku, 0)
            quantity = min(missing, warehouse.available(sku, order.service))
            if quantity > 0:
                held[sku] = held.get(sku, 0) + quantity
                warehouse.reserved[sku] += quantity
                if held == order.lines:
                    warehouse.remove_waiting(order.id)
                    self.ship(order, warehouse, now)

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heapq.heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            waiting = warehouse.remove_waiting(order_id)
            if waiting is not None:
                if not self.ship_from_best(waiting.order, expiration):
                    self.canceled.append(waiting.order)
                for sku in waiting.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        time, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        if quantity < 0:
            unreserved = warehouse.stock[sku] - warehouse.reserved[sku]
            quantity = max(quantity, -unreserved)
            change = StockChange(time, kind, warehouse_id, sku, quantity)
        warehouse.stock[sku] += quantity
        self.history.append(change)
        self.serve_waiting(warehouse, sku, time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    if time.tzinfo is UTC:
        return time
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


# What the two kinds of events look like when json.dumps writes them in the usual order. Lines that
# match are valid, apart from the time and the warehouse. All others, also those with unusual but
# valid values, are left to the JSON parser.
TEXT = r'[^"\\\x00-\x1f]'
NUMBER = r"-?(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,18})?"
LINE = rf'\{{"sku": "{TEXT}*", "quantity": [1-9][0-9]{{0,8}}\}}'
EVENT_LINES = re.compile(
    rf'(?:\{{"type": "(?:'
    rf'order", "id": "({TEXT}+)", "time": "({TEXT}*)", '
    rf'"customer": "({TEXT}*(?:\\u[0-9a-f]{{4}}{TEXT}*)*)", '
    rf'"latitude": ({NUMBER}), "longitude": ({NUMBER}), "express": (true|false), '
    rf'"lines": \[({LINE}(?:, {LINE})*)\]'
    rf'|(delivery|return|correction)", "time": "({TEXT}*)", "warehouse": "({TEXT}*)", '
    rf'"sku": "({TEXT}*)", "quantity": (-?[1-9][0-9]{{0,8}})'
    rf")\}}|([^\n]*))\n"
)
SKU_AND_QUANTITY = re.compile(rf'"sku": "({TEXT}*)", "quantity": ([0-9]+)')


def parse_order(record: dict[str, Any]) -> Order:
    lines: dict[str, int] = {}
    for line in record["lines"]:
        sku = line["sku"]
        lines[sku] = lines.get(sku, 0) + int(line["quantity"])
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


def parse_block(
    path: Path, start: int, stop: int, warehouses: dict[str, Warehouse]
) -> tuple[Any, ...]:
    """Parse the lines of events that begin in a part of the file.

    Return columns of values that marshal can store. These are the columns of the orders, those of the stock changes, a byte for each event that is
    1 for an order, and the number of malformed lines. Everything is sorted by time. Times are text
    in UTC, all in the format of isoformat(), which sorts in the order of time.
    """
    text = read_lines(path, start, stop).decode()
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text and not text.endswith("\n"):
        text += "\n"
    # Values that occur again and again are parsed once. As marshal stores an object only once,
    # the process that reads the columns has less to do, too.
    places: dict[tuple[str, str], Place] = {}
    customers: dict[str, str] = {}
    baskets: dict[str, dict[str, int]] = {}
    orders: list[tuple[Any, ...]] = []
    changes: list[tuple[Any, ...]] = []
    times: list[tuple[str, int]] = []  # with 1 for an order
    malformed = 0
    for (
        order_id, order_time, customer_text, latitude, longitude, express, lines_text,
        kind, change_time, warehouse, sku, quantity_text, other,
    ) in EVENT_LINES.findall(text):  # fmt: skip
        try:
            if order_id:
                time = parse_time(order_time).isoformat()
                customer = customers.get(customer_text)
                if customer is None:
                    customer = (
                        json.loads(f'"{customer_text}"') if "\\" in customer_text else customer_text
                    )
                    customer = customers[customer_text] = customer or "(unknown)"
                place = places.get((latitude, longitude))
                if place is None:
                    place = places[latitude, longitude] = float(latitude), float(longitude)
                lines = baskets.get(lines_text)
                if lines is None:
                    lines = baskets[lines_text] = {}
                    for sku, quantity in SKU_AND_QUANTITY.findall(lines_text):
                        sku = sys.intern(sku)
                        lines[sku] = lines.get(sku, 0) + int(quantity)
                orders.append((time, order_id, customer, place, express == "true", lines))
                times.append((time, 1))
            elif kind:
                quantity = int(quantity_text)
                if warehouse not in warehouses or (quantity < 0 and kind != "correction"):
                    malformed += 1
                    continue
                time = parse_time(change_time).isoformat()
                changes.append(
                    (time, sys.intern(kind), sys.intern(warehouse), sys.intern(sku), quantity)
                )
                times.append((time, 0))
            else:
                record = json.loads(other)
                if record["type"] == "order":
                    order = parse_order(record)
                    time = order.time.isoformat()
                    is_express = order.service is EXPRESS
                    orders.append(
                        (time, order.id, order.customer, order.place, is_express, order.lines)
                    )
                    times.append((time, 1))
                else:
                    change = parse_stock_change(record, warehouses)
                    time = change.time.isoformat()
                    changes.append((time, *change[1:]))
                    times.append((time, 0))
        except KeyError, TypeError, ValueError:
            malformed += 1
    for rows in (orders, changes, times):
        rows.sort(key=itemgetter(0))
    is_order = bytes(map(itemgetter(1), times))
    return list(zip(*orders)), list(zip(*changes)), is_order, malformed


def build_events(columns: tuple[Any, ...]) -> Iterator[Event]:
    """Return the events of a block, in the order of their time."""
    order_columns, change_columns, is_order, _ = columns
    orders = changes = iter(())
    if order_columns:
        times, ids, customers, places, express, lines = order_columns
        services = map((STANDARD, EXPRESS).__getitem__, express)
        times = map(datetime.fromisoformat, times)
        orders = map(make_order, zip(ids, times, customers, places, services, lines))
    if change_columns:
        times = map(datetime.fromisoformat, change_columns[0])
        changes = map(make_stock_change, zip(times, *change_columns[1:]))
    # Take the next order or the next change, as is_order says.
    return map(next, map((changes, orders).__getitem__, is_order))


def read_lines(path: Path, start: int, stop: int) -> bytes:
    """Return the lines that begin in this part of the file, all of them whole."""
    with open(path, "rb") as file:
        if start:
            # A line begins at the start only if the byte before it ends the previous one.
            start -= 1
            file.seek(start)
        data = file.read(stop - start)
        if start:
            first_end = data.find(b"\n") + 1
            if not first_end:
                return b""  # One line covers the whole part, and began earlier.
            data = data[first_end:]
        if data and not data.endswith(b"\n"):
            with open(path, "rb") as rest:
                rest.seek(stop)
                data += rest.readline()
    return data


def start_process(function: Callable[..., Any], *arguments: Any) -> tuple[int, io.FileIO]:
    """Call the function in a copy of this process, and return its id and a pipe for the result.

    The copy has all the objects that exist now, so that only the result must be sent.
    """
    reader, writer = os.pipe()
    process = os.fork()
    if process:
        os.close(writer)
        return process, open(reader, "rb", buffering=0)
    # From here on this is the new process. It must never return to the code of its parent.
    status = 1
    try:
        with open(writer, "wb", buffering=0) as pipe:
            result = memoryview(marshal.dumps(function(*arguments)))
            while result:
                result = result[pipe.write(result) :]
        status = 0
    except BaseException:
        sys.excepthook(*sys.exc_info())
    finally:
        os._exit(status)


def read_events(path: Path, warehouses: dict[str, Warehouse]) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    size = os.path.getsize(path)
    count = max(1, min(BLOCKS, size // SMALLEST_BLOCK)) if hasattr(os, "fork") else 1
    bounds = [size * number // count for number in range(count + 1)]
    workers = [
        start_process(parse_block, path, start, stop, warehouses)
        for start, stop in pairwise(bounds[1:])
    ]
    columns = parse_block(path, 0, bounds[1], warehouses)
    events = list(build_events(columns))
    malformed = columns[-1]
    for _, pipe in workers:
        with pipe:
            columns = marshal.loads(pipe.readall())
        events += build_events(columns)
        malformed += columns[-1]
    events.sort(key=attrgetter("time"))  # fast, because each block is sorted already
    for process, _ in workers:  # only now, because they need some time to end
        os.waitpid(process, 0)
    return events, malformed


def read_columns(path: str, *names: str) -> Iterator[tuple[str | None, ...]]:
    """Return the named columns of each row in a CSV file, with None where a row is too short."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = csv.reader(file)
        header = next(rows, [])
        positions = {name: position for position, name in enumerate(header)}
        pick = itemgetter(*[positions[name] for name in names]) if header else None
        for row in rows:
            if len(row) < len(header):
                if not row:
                    continue
                row += [None] * (len(header) - len(row))
            yield pick(row)


def read_warehouses(folder: Path) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses: dict[str, Warehouse] = {}
    names = "id", "latitude", "longitude", "seconds_per_line"
    for warehouse_id, latitude, longitude, seconds in read_columns(
        f"{folder}/warehouses.csv", *names
    ):
        place = float(latitude), float(longitude)
        warehouses[warehouse_id] = Warehouse(warehouse_id, place, int(seconds))
    for warehouse_id, sku, quantity in read_columns(
        f"{folder}/stock.csv", "warehouse", "sku", "quantity"
    ):
        if warehouse_id in warehouses and quantity and quantity.isdecimal():
            stock = warehouses[warehouse_id].stock
            stock[sku] = stock.get(sku, 0) + int(quantity)
    return warehouses


def review_history(simulation: Simulation, start: int, stop: int) -> tuple[Any, ...]:
    """Evaluate the shipments and movements in a part of the history.

    Return the minutes from the order to its arrival by warehouse, the number of late orders,
    those that are latest as sortable tuples, the units by warehouse and kind, and the units by
    hour, all in values that marshal can store.
    """
    minutes: dict[str, list[float]] = {warehouse_id: [] for warehouse_id in simulation.warehouses}
    late = []
    history = simulation.history[start:stop]
    for shipment in simulation.make_shipments(history):
        order, warehouse_id, arrival, delay = shipment
        minutes[warehouse_id].append((arrival - order.time) / MINUTE)
        if delay > NO_TIME:
            late.append(shipment)
    for values in minutes.values():
        values.sort()  # Sorting all of them together is fast then.
    late.sort(key=lambda shipment: (-shipment.delay, shipment.order.id))
    latest = [
        (-(delay // MICROSECOND), order.id, order.customer, warehouse_id, delay // MINUTE)
        for order, warehouse_id, _, delay in late[:ROWS_SHOWN]
    ]
    movements = simulation.make_movements(history)
    return minutes, len(late), latest, dict(count_units(movements)), count_hours(movements)


def describe_orders(
    simulation: Simulation, reviews: list[tuple[Any, ...]] | None = None
) -> list[str]:
    """Describe the orders, if possible from reviews that cover the whole history."""
    if reviews is None:
        reviews = [review_history(simulation, 0, len(simulation.history))]
    shipped = sum([len(values) for minutes, *_ in reviews for values in minutes.values()])
    late = sum([count for _, count, *_ in reviews])
    latest = sorted([row for _, _, rows, *_ in reviews for row in rows], key=itemgetter(0, 1))
    waiting = sum([len(warehouse.waiting) for warehouse in simulation.warehouses.values()])
    return [
        f"Orders: {shipped} shipped, {late} of them late, "
        f"{len(simulation.canceled)} canceled, {waiting} still waiting",
        "Late orders",
        *[
            f"  {order_id} | {customer} | {warehouse_id} | {minutes} min late"
            for _, order_id, customer, warehouse_id, minutes in latest[:ROWS_SHOWN]
        ],
    ]


def median(numbers: list[float]) -> float:
    """Return the same as statistics.median, which takes long to import."""
    numbers = sorted(numbers)
    middle = len(numbers) // 2
    if len(numbers) % 2:
        return numbers[middle]
    return (numbers[middle - 1] + numbers[middle]) / 2


def count_units(movements: list[StockChange]) -> dict[str, dict[str, int]]:
    """Return the units that were moved, by warehouse and kind of movement."""
    units = defaultdict(lambda: dict.fromkeys((*CHANGE_KINDS, "shipment"), 0))
    for _, kind, warehouse_id, _, quantity in movements:
        units[warehouse_id][kind] += quantity
    return units


def describe_warehouses(simulation: Simulation, reviews: list[tuple[Any, ...]]) -> list[str]:
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = []
        for kind in (*CHANGE_KINDS, "shipment"):
            units = sum([review[3].get(warehouse_id, {}).get(kind, 0) for review in reviews])
            moved.append(f"{kind} {units:+}")
        minutes = [value for review in reviews for value in review[0][warehouse_id]]
        typical = f"{median(minutes):.0f} min" if minutes else "-"
        lines.append(f"  {warehouse_id}: {len(minutes)} orders, median {typical}")
        lines.append(f"    {', '.join(moved)}, stock at the end {warehouse.stock.total()}")
    return lines


def count_hours(movements: list[StockChange]) -> dict[str, int]:
    """Return the units moved in each hour. The movements are in the order of their time."""
    units: dict[str, int] = {}
    quantities = list(map(abs, map(itemgetter(4), movements)))
    start = 0
    while start < len(movements):
        hour = movements[start][0].replace(minute=0, second=0, microsecond=0)
        last = hour + timedelta(minutes=59, seconds=59, microseconds=999_999)
        end = bisect_right(movements, last, lo=start, key=itemgetter(0))
        units[hour.isoformat(" ", "minutes")[:16]] = sum(quantities[start:end])
        start = end
    return units


def describe_hours(reviews: list[tuple[Any, ...]]) -> list[str]:
    units: Counter[str] = Counter()
    for *_, hours in reviews:
        units.update(hours)
    busiest = sorted(units.items(), key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    return ["Busiest hours", *[f"  {hour}: {n} units" for hour, n in busiest]]


def main() -> None:
    gc.disable()  # There are no cycles worth collecting, and the program ends soon.
    folder = sys.argv[1]
    simulation = Simulation(read_warehouses(folder))
    events, malformed = read_events(f"{folder}/events.jsonl", simulation.warehouses)
    # While the simulation goes on, other processes already evaluate what has happened so far.
    use_processes = len(events) > EVENTS_FOR_PROCESSES and hasattr(os, "fork")
    shares = SHARES if use_processes else (0, 1)
    processes = []
    reviewed = 0
    for begin, end in pairwise([round(len(events) * share) for share in shares]):
        for event in events[begin:end]:
            simulation.handle(event)
        if end < len(events):
            length = len(simulation.history)
            processes.append(start_process(review_history, simulation, reviewed, length))
            reviewed = length
    reviews = [review_history(simulation, reviewed, len(simulation.history))]
    for process, pipe in processes:
        with pipe:
            reviews.append(marshal.loads(pipe.readall()))
        os.waitpid(process, 0)
    report = [f"Events: {len(events)}, and {malformed} malformed"]
    report += describe_orders(simulation, reviews)
    report += describe_warehouses(simulation, reviews) + describe_hours(reviews)
    print("\n".join(report))
    sys.stdout.flush()
    os._exit(0)  # Skip freeing hundreds of thousands of objects one by one.


if __name__ == "__main__":
    main()

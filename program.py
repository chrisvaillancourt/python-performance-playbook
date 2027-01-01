"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The program is written for speed. Child processes read the events and measure the distances,
the replay itself can't be split. Modules that are slow to import (json, csv, re, dataclasses,
typing, statistics, pathlib) are avoided or imported only when they are needed.
"""

import fcntl
import gc
import marshal
import os
import sys
from _csv import reader as read_csv  # csv without the Python part, which imports re
from bisect import bisect_right
from _json import make_scanner  # the parser in C that json.loads calls
from collections import Counter, namedtuple
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from itertools import accumulate, chain, islice, repeat
from math import asin, cos, radians, sin, sqrt
from operator import attrgetter, itemgetter
from sys import intern  # Equal interned strings are one object, which makes dicts faster.

EARTH_DIAMETER_KM = 2 * 6371.0
TRUCK_KM_PER_HOUR = 60
NO_TIME = timedelta()
MINUTE = timedelta(minutes=1)
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
MIN_BYTES_FOR_CHILDREN = 500_000  # a smaller file isn't worth other processes
# Relative sizes of the parts of the events that this process and its children (one for each
# other CPU) parse. This one gets less because it also collects the results of the others.
PART_SIZES = (3, 4, 4, 4)
ROUNDS = 4  # Each part is parsed in so many steps, so that results can be collected early.
PIPE_BYTES = 1 << 20  # lets a child go on when its last result hasn't been collected yet
# Costs are compared after rounding to 3 decimals. If they differ by more than this before,
# rounding, which is slow, can't change which is lower.
ROUNDING_MARGIN = 0.002

type Place = tuple[float, float]  # latitude and longitude in degrees
type Route = tuple[tuple[float, ...], tuple[str, ...]]  # distances, and the warehouses' ids
type Event = Order | StockChange

lazy from collections.abc import Iterable, Iterator
lazy from typing import BinaryIO

# The rules for one kind of shipping:
#   promise: timedelta from the order to its arrival
#   patience: timedelta that an order waits for missing units
#   km_per_backlog_minute: how much farther we drive to avoid a minute of backlog
#   units_left: units of each product that such an order must leave in the warehouse
Service = namedtuple("Service", "promise patience km_per_backlog_minute units_left")
EXPRESS = Service(timedelta(hours=8), timedelta(minutes=30), 2.0, 0)
STANDARD = Service(timedelta(hours=24), timedelta(minutes=90), 0.5, 2)

# Events and shipments are named tuples because these can be created without running Python code.
# lines: dict from sku to quantity
Order = namedtuple("Order", "id time customer place service lines")
StockChange = namedtuple("StockChange", "time kind warehouse sku quantity")
# warehouse: its id; delay: timedelta, negative if the order arrives early
Shipment = namedtuple("Shipment", "order warehouse arrival delay")
new_tuple = tuple.__new__  # new_tuple(Order, values) is a fast Order(*values)


class Reservation:
    """An order that waits in a warehouse, and the units that are reserved for it."""

    __slots__ = ("held", "missing", "order")

    def __init__(self, order: Order) -> None:
        self.order = order
        self.held: dict[str, int] = {}
        self.missing = sum(order.lines.values())


class Warehouse:
    __slots__ = (
        "busy_until", "durations", "free", "id", "moved", "place", "reserved", "seconds_per_line",
        "time_per_line", "waiting", "wanted",
    )  # fmt: skip

    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: dict[str, int] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.time_per_line = timedelta(seconds=seconds_per_line)
        self.busy_until = datetime.min.replace(tzinfo=UTC)
        self.free = dict(stock or {})  # units in stock that aren't reserved
        self.reserved: Counter[str] = Counter()
        self.waiting: dict[str, Reservation] = {}  # by order id, the oldest first
        self.wanted: dict[str, dict[str, Reservation]] = {}  # the same for each sku
        self.moved = dict.fromkeys((*CHANGE_KINDS, "shipment"), 0)  # units by kind of movement
        self.durations: list[timedelta] = []  # from order to arrival, for each shipment

    @property
    def stock(self) -> Counter[str]:
        """All units in the warehouse, also the reserved ones."""
        stock = Counter(self.free)
        stock.update(self.reserved)
        return stock

    def count_fillable(self, order: Order) -> int:
        left = order.service.units_left
        free = self.free
        return sum(max(0, min(n, free.get(sku, 0) - left)) for sku, n in order.lines.items())

    def cost(self, distance: float, service: Service, now: datetime) -> float:
        """Return the distance in km with an extra for the work that is still open, unrounded."""
        if self.busy_until <= now:
            return distance
        return distance + (self.busy_until - now) / MINUTE * service.km_per_backlog_minute

    def add_waiting(self, order: Order) -> None:
        reservation = self.waiting[order.id] = Reservation(order)
        for sku in order.lines:
            self.wanted.setdefault(sku, {})[order.id] = reservation

    def remove_waiting(self, reservation: Reservation) -> None:
        """End the reservation and make its units free again."""
        order = reservation.order
        del self.waiting[order.id]
        for sku in order.lines:
            del self.wanted[sku][order.id]
        for sku, quantity in reservation.held.items():
            self.reserved[sku] -= quantity
            self.free[sku] += quantity


def to_site(place: Place) -> tuple[float, float, float]:
    """Return half the latitude and half the longitude in radians, and the latitude's cosine."""
    phi = radians(place[0])
    return phi / 2, radians(place[1]) / 2, cos(phi)


def distances_km(sites: list[tuple[float, float, float]], place: Place) -> list[float]:
    """Return the lengths of the great circles between the sites (see to_site) and a place."""
    half_phi2, half_lambda2, cos_phi2 = to_site(place)
    return [
        EARTH_DIAMETER_KM * asin(sqrt(
            sin(half_phi2 - half_phi1) ** 2
            + cos_phi1 * cos_phi2 * sin(half_lambda2 - half_lambda1) ** 2
        ))
        for half_phi1, half_lambda1, cos_phi1 in sites
    ]  # fmt: skip


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    return distances_km([to_site(start)], end)[0]


def find_routes(places: Iterable[Place], warehouses: dict[str, Warehouse]) -> dict[Place, Route]:
    """Return the distances from each place to all warehouses, the nearest first."""
    sites = [to_site(warehouse.place) for warehouse in warehouses.values()]
    routes = {}
    sequences: dict[tuple[str, ...], tuple[str, ...]] = {}  # to share equal tuples of ids
    for place in places:
        pairs = sorted(zip(distances_km(sites, place), warehouses))
        distances, ids = zip(*pairs)
        routes[place] = distances, sequences.setdefault(ids, ids)
    return routes


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.order_ids: set[str] = set()
        self.movements: list[StockChange] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[datetime, str, str]] = []
        self.drives: dict[int, timedelta] = {}  # by minutes, because creating them is slow
        self.routes: dict[Place, Route] = {}  # may be filled in advance, see read_events

    def handle(self, event: Event) -> None:
        time = event.time
        if self.expirations and self.expirations[0][0] <= time:
            self.expire_reservations(time)
        if isinstance(event, StockChange):
            self.change_stock(event)
            return
        order_id = event.id
        if order_id not in self.order_ids:
            self.order_ids.add(order_id)
            if not self.ship_from_best(event, time):
                self.reserve(event)

    def route(self, place: Place) -> Route:
        if place not in self.routes:
            self.routes.update(find_routes({place}, self.warehouses))
        return self.routes[place]

    def ship_from_best(self, order: Order, now: datetime) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        _, _, _, place, service, lines = order
        _, _, km_per_backlog_minute, units_left = service
        needs = lines.items()
        warehouses = self.warehouses
        best = None
        best_cost = limit = float("inf")
        for distance, warehouse_id in zip(*(self.routes.get(place) or self.route(place))):
            if distance > limit:
                break  # All others are even farther away, and the cost is at least the distance.
            warehouse = warehouses[warehouse_id]
            free = warehouse.free
            for sku, quantity in needs:
                if free.get(sku, 0) - units_left < quantity:
                    break
            else:
                cost = distance  # from here on like Warehouse.cost
                if warehouse.busy_until > now:
                    cost += (warehouse.busy_until - now) / MINUTE * km_per_backlog_minute
                if cost < best_cost - ROUNDING_MARGIN or (
                    cost <= limit
                    and (round(cost, 3), warehouse_id) < (round(best_cost, 3), best.id)
                ):
                    best, best_cost, best_distance = warehouse, cost, distance
                    limit = cost + ROUNDING_MARGIN
        if best is None:
            return False
        self.ship(order, best, best_distance, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, distance: float, now: datetime) -> None:
        _, time, _, _, service, lines = order
        free, warehouse_id, movements = warehouse.free, warehouse.id, self.movements
        units = 0
        for sku, quantity in lines.items():
            free[sku] -= quantity
            units -= quantity
            movements.append(
                new_tuple(StockChange, (now, "shipment", warehouse_id, sku, -quantity))
            )
        warehouse.moved["shipment"] += units
        start = warehouse.busy_until
        if start < now:
            start = now
        done = start + len(lines) * warehouse.time_per_line
        warehouse.busy_until = done
        minutes = round(distance / TRUCK_KM_PER_HOUR * 60)
        drive = self.drives.get(minutes)
        if drive is None:
            drive = self.drives[minutes] = minutes * MINUTE
        arrival = done + drive
        duration = arrival - time
        warehouse.durations.append(duration)
        self.shipments.append(
            new_tuple(Shipment, (order, warehouse_id, arrival, duration - service.promise))
        )

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        fillable = {w.id: w.count_fillable(order) for w in self.warehouses.values()}
        most = max(fillable.values())
        _, warehouse_id = min(
            (round(self.warehouses[id].cost(distance, order.service, order.time), 3), id)
            for distance, id in zip(*self.route(order.place))
            if fillable[id] == most
        )
        warehouse = self.warehouses[warehouse_id]
        warehouse.add_waiting(order)
        heappush(self.expirations, (order.time + order.service.patience, order.id, warehouse_id))
        for sku in order.lines:
            self.serve_waiting(warehouse, sku, order.time)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: datetime) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        wanted = warehouse.wanted.get(sku)
        if not wanted or warehouse.free.get(sku, 0) <= 0:
            return
        for reservation in list(wanted.values()):
            order, held = reservation.order, reservation.held
            missing = order.lines[sku] - held.get(sku, 0)
            quantity = min(missing, warehouse.free[sku] - order.service.units_left)
            if quantity > 0:
                held[sku] = held.get(sku, 0) + quantity
                warehouse.free[sku] -= quantity
                warehouse.reserved[sku] += quantity
                reservation.missing -= quantity
                if not reservation.missing:
                    warehouse.remove_waiting(reservation)
                    self.ship(order, warehouse, distance_km(warehouse.place, order.place), now)

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            reservation = warehouse.waiting.get(order_id)
            if reservation is not None:
                warehouse.remove_waiting(reservation)
                if not self.ship_from_best(reservation.order, expiration):
                    self.canceled.append(reservation.order)
                for sku in reservation.held:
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
        warehouse.moved[kind] += quantity
        self.movements.append(change)
        if sku in warehouse.wanted:
            self.serve_waiting(warehouse, sku, time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    if time.tzinfo is UTC:
        return time
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


class ScannerOptions:
    """The options of json.loads, in the form that make_scanner expects."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = float  # float() knows NaN, Infinity and -Infinity


def parse_unusual_json(line: str) -> object:
    """Parse a line that the scanner alone can't, because it is broken or has outer spaces."""
    import json

    return json.loads(line)


def parse_lines(
    data: bytes, warehouses: dict[str, Warehouse], places: dict[Place, Place]
) -> tuple:
    """Parse lines of events.jsonl into values that marshal can send to another process.

    Return the fields of the orders and those of the stock changes, each as a list of columns,
    then the sequence of the events by time as indexes into orders + changes, then the number of
    malformed lines and the routes to new places, which are added to `places`. Times are ISO
    texts in UTC, and services whether it's express.
    """
    if b"\r" in data:  # Accept the same line ends as a file in text mode.
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    lines = data.decode("utf-8").split("\n")
    if not lines[-1]:
        lines.pop()  # not a line, but the end of the last one
    scan = make_scanner(ScannerOptions)
    orders: list[tuple] = []
    changes: list[tuple] = []
    times: list[datetime] = []  # of the events as in the file
    is_change: list[bool] = []
    known_places = len(places)
    customers: dict[str, str] = {}  # Equal values become one object, which is sent only once.
    malformed = 0
    for line in lines:
        try:
            try:
                record, end = scan(line, 0)
                if end != len(line):
                    record = parse_unusual_json(line)
            except StopIteration:
                record = parse_unusual_json(line)
            kind = record["type"]
            time_text = record["time"]
            time = parse_time(time_text)
            if not time_text.endswith("Z"):
                time_text = time.isoformat()
            if kind == "order":
                order_lines: dict[str, int] = {}
                for order_line in record["lines"]:
                    sku = order_line["sku"]
                    if type(sku) is str:
                        sku = intern(sku)
                    order_lines[sku] = order_lines.get(sku, 0) + int(order_line["quantity"])
                order_id = record["id"]
                if not order_id or not order_lines or min(order_lines.values()) <= 0:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                place = float(record["latitude"]), float(record["longitude"])
                customer = record.get("customer") or "(unknown)"
                if type(customer) is str:
                    customer = customers.setdefault(customer, customer)
                orders.append((
                    order_id,
                    time_text,
                    customer,
                    places.setdefault(place, place),
                    bool(record.get("express")),
                    order_lines,
                ))  # fmt: skip
                is_change.append(False)
            else:
                warehouse, sku, quantity = record["warehouse"], record["sku"], record["quantity"]
                quantity = int(quantity)
                if type(sku) is str:
                    sku = intern(sku)
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                changes.append((time_text, intern(kind), intern(warehouse), sku, quantity))
                is_change.append(True)
            times.append(time)
        except (KeyError, TypeError, ValueError):
            malformed += 1
    next_order, next_change = iter(range(len(orders))), iter(range(len(orders), len(times)))
    indexes = [next(next_change if flag else next_order) for flag in is_change]
    sequence = [indexes[i] for i in sorted(range(len(times)), key=times.__getitem__)]
    routes = find_routes(islice(places, known_places, None), warehouses)
    return list(zip(*orders)), list(zip(*changes)), sequence, malformed, routes


def build_events(order_columns: list[tuple], change_columns: list[tuple], sequence: list[int]) -> list[Event]:
    """Return the events from the results of parse_lines. The loops run in C."""
    events: list[Event] = []
    if order_columns:
        ids, times, customers, places, are_express, lines = order_columns
        times = map(datetime.fromisoformat, times)
        services = map((STANDARD, EXPRESS).__getitem__, are_express)
        rows = zip(ids, times, customers, places, services, lines)
        events += map(new_tuple, repeat(Order), rows)
    if change_columns:
        times, *others = change_columns
        rows = zip(map(datetime.fromisoformat, times), *others)
        events += map(new_tuple, repeat(StockChange), rows)
    return list(map(events.__getitem__, sequence))


def split_lines(data: bytes, sizes: tuple[int, ...]) -> list[bytes]:
    """Split the data at line ends into parts with roughly these relative sizes."""
    targets = [len(data) * total // sum(sizes) for total in accumulate(sizes)]
    ends = [data.find(b"\n", target) + 1 or len(data) for target in targets[:-1]]
    return [data[start:end] for start, end in zip([0, *ends], [*ends, len(data)])]


def parse_in_rounds(part: bytes, warehouses: dict[str, Warehouse]) -> Iterator[tuple]:
    places: dict[Place, Place] = {}
    for data in split_lines(part, (1,) * ROUNDS):
        yield parse_lines(data, warehouses, places)


def start_child(part: bytes, warehouses: dict[str, Warehouse]) -> tuple[int, BinaryIO]:
    """Parse the lines in a child process. Return its id and a pipe with the results."""
    receiver, sender = os.pipe()
    child = os.fork()
    if child:
        os.close(sender)
        return child, open(receiver, "rb")
    status = 1
    try:
        os.close(receiver)
        try:
            fcntl.fcntl(sender, fcntl.F_SETPIPE_SZ, PIPE_BYTES)
        except OSError:
            pass  # The system allows only small pipes, which are slower.
        with open(sender, "wb") as file:
            for result in parse_in_rounds(part, warehouses):
                message = marshal.dumps(result)
                file.write(len(message).to_bytes(8))
                file.write(message)
                file.flush()
        status = 0
    except BaseException:
        sys.excepthook(*sys.exc_info())
    finally:
        os._exit(status)  # The child must not go on with the work of its parent.


def receive(pipe: BinaryIO) -> tuple:
    size = int.from_bytes(pipe.read(8))
    message = pipe.read(size)
    if not size or len(message) < size:
        raise RuntimeError("a child process could not parse the events")
    return marshal.loads(message)


def read_events(
    path: str | os.PathLike[str],
    warehouses: dict[str, Warehouse],
    routes: dict[Place, Route] | None = None,
) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines.

    The routes to the places of the orders are added to `routes`.
    """
    with open(path, "rb") as file:
        data = file.read()
    sizes = PART_SIZES if len(data) >= MIN_BYTES_FOR_CHILDREN else (1,)
    own_part, *parts = split_lines(data, sizes)
    children = [start_child(part, warehouses) for part in parts]
    events_by_part: list[list[Event]] = [[] for _ in sizes]
    malformed = 0
    for own_result in parse_in_rounds(own_part, warehouses):
        results = chain([own_result], (receive(pipe) for _, pipe in children))
        for events, (orders, changes, sequence, malformed_here, new_routes) in zip(
            events_by_part, results
        ):
            events += build_events(orders, changes, sequence)
            malformed += malformed_here
            if routes is not None:
                routes.update(new_routes)
    for child, pipe in children:
        pipe.close()
        os.waitpid(child, 0)
    events = list(chain.from_iterable(events_by_part))
    events.sort(key=attrgetter("time"))  # Stable: equal times stay in the order of the file.
    return events, malformed


def read_rows(path: str, *columns: str) -> list[list[str | None]]:
    """Return the named columns of a CSV file, with None where a row is too short."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = read_csv(file)
        header = next(filter(None, rows), [])
        # If a name is repeated, the last column counts.
        indexes = [len(header) - 1 - header[::-1].index(name) for name in columns]
        width = max(indexes) + 1
        return [
            [row[i] for i in indexes]
            if len(row) >= width
            else [row[i] if i < len(row) else None for i in indexes]
            for row in rows
            if row
        ]


def read_warehouses(folder: str | os.PathLike[str]) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses: dict[str, Warehouse] = {}
    path = os.path.join(folder, "warehouses.csv")
    for id, latitude, longitude, seconds in read_rows(
        path, "id", "latitude", "longitude", "seconds_per_line"
    ):
        id = intern(id)
        warehouses[id] = Warehouse(id, (float(latitude), float(longitude)), int(seconds))
    for id, sku, quantity in read_rows(
        os.path.join(folder, "stock.csv"), "warehouse", "sku", "quantity"
    ):
        if id in warehouses and quantity and quantity.isdecimal():
            free = warehouses[id].free
            sku = intern(sku or "")
            free[sku] = free.get(sku, 0) + int(quantity)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    late = [shipment for shipment in simulation.shipments if shipment.delay > NO_TIME]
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
    ordered = sorted(durations, key=timedelta.total_seconds)  # Floats are compared faster.
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle] / MINUTE
    return (ordered[middle - 1] / MINUTE + ordered[middle] / MINUTE) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        durations = warehouse.durations
        typical = f"{median_minutes(durations):.0f} min" if durations else "-"
        moved = ", ".join(f"{kind} {n:+}" for kind, n in warehouse.moved.items())
        lines.append(f"  {warehouse_id}: {len(durations)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[StockChange]) -> list[str]:
    """Add up the units by hour. The movements have to be in the order of time."""
    get_time, get_quantity = itemgetter(0), itemgetter(4)
    units: list[tuple[int, datetime]] = []
    start = 0
    while start < len(movements):
        hour = get_time(movements[start]).replace(minute=0, second=0, microsecond=0)
        last = hour.replace(minute=59, second=59, microsecond=999_999)
        end = bisect_right(movements, last, lo=start, key=get_time)
        units.append((-sum(map(abs, map(get_quantity, movements[start:end]))), hour))
        start = end
    busiest = sorted(units)[:ROWS_SHOWN]
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {-n} units" for n, hour in busiest)]


def main() -> None:
    gc.disable()  # There are many objects but hardly any cycles.
    folder = sys.argv[1]
    simulation = Simulation(read_warehouses(folder))
    events, malformed = read_events(
        os.path.join(folder, "events.jsonl"), simulation.warehouses, simulation.routes
    )
    for event in events:
        simulation.handle(event)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # Skip the slow release of all objects.


if __name__ == "__main__":
    main()

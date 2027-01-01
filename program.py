"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast:
- Inside the program a time is a whole number of microseconds since 1970 ("ticks"), kept in a
  float, because Python is slower with integers of this size. That is exact for every
  microsecond until the year 2255, and for every full second in any year. The properties `time`,
  `arrival` and `delay` convert it to a datetime or timedelta.
- Events are tuples with named properties. They are quick to create, and the plain tuples in
  them can be sent between processes with marshal. Hot code unpacks them.
- Large files are parsed in small parts by several processes, which also measure the distances.
  Meanwhile the main process already simulates the parts that have arrived. This works because
  the file is roughly in the order of time. If it turns out not to be, the simulation restarts.
- Only light modules are imported: `_csv` and `_json` are the C parts of csv and json.
"""

import gc
import marshal
import os
import sys
from _csv import reader as csv_reader
from _json import make_scanner
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from io import BufferedReader
from fcntl import F_SETPIPE_SZ, fcntl
from heapq import heappop, heappush
from math import asin, cos, radians, sin, sqrt
from mmap import ACCESS_READ, mmap
from operator import itemgetter

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
TICK = timedelta(microseconds=1)
SECOND = 1e6  # in ticks
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
LONG_AGO = -1e18  # ticks before the year 1
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
# Costs are compared after rounding to 3 decimals. Rounding is slow, and it can only matter for
# costs that are closer to each other than this.
ROUNDING_KM = 0.002
PARSERS = 3  # processes that parse, beside the main process that simulates
FIRST_PART_BYTES = 60_000  # small, so that the simulation can start early
MAX_PART_BYTES = 400_000
SIZE_BYTES = 8  # for the size of a message, which is sent before it
# How much later than the events before it an event may be in the file without a restart.
EXPECTED_DISORDER = 20 * MINUTE

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange
type Route = tuple[tuple[int, ...], tuple[float, ...]]
"""The positions of the warehouses, the nearest first, and the distance of each position."""

new_tuple = tuple.__new__  # creates an Order, StockChange or Shipment from a tuple of its fields


def to_ticks(time: datetime) -> float:
    since = time - EPOCH
    return (since.days * 86_400 + since.seconds) * SECOND + since.microseconds


def to_datetime(ticks: float) -> datetime:
    return EPOCH + ticks * TICK


class Service:
    """The rules for one kind of shipping."""

    __slots__ = ("km_per_backlog_minute", "patience", "promise", "units_left")

    def __init__(
        self, promise: float, patience: float, km_per_backlog_minute: float, units_left: int
    ) -> None:
        self.promise = promise  # ticks from the order to its arrival
        self.patience = patience  # how many ticks an order waits for missing units
        self.km_per_backlog_minute = km_per_backlog_minute  # detour to avoid a minute of backlog
        self.units_left = units_left  # units of each product that must stay in the warehouse


EXPRESS = Service(8 * HOUR, 30 * MINUTE, 2.0, 0)
STANDARD = Service(24 * HOUR, 90 * MINUTE, 0.5, 2)


class Order(tuple):
    """The fields (ticks, id, customer, place, is_express, lines, route).

    `lines` has a pair of product and quantity for each different product. `route` is None until
    the distances are known.
    """

    __slots__ = ()

    def __new__(
        cls, id: str, time: datetime, customer: str, place: Place, service: Service, lines: Counter
    ) -> Order:
        fields = (to_ticks(time), id, customer, place, service is EXPRESS, (*lines.items(),), None)
        return new_tuple(cls, fields)

    id = property(itemgetter(1))
    customer = property(itemgetter(2))
    place = property(itemgetter(3))
    lines = property(itemgetter(5))

    @property
    def time(self) -> datetime:
        return to_datetime(self[0])

    @property
    def service(self) -> Service:
        return EXPRESS if self[4] else STANDARD

    def __eq__(self, other: object) -> bool:
        """Compare everything but the route, which follows from the place."""
        if type(other) is not Order:
            return NotImplemented
        return self[:5] == other[:5] and dict(self.lines) == dict(other.lines)

    __hash__ = None


class StockChange(tuple):
    """The fields (ticks, kind, warehouse, sku, quantity)."""

    __slots__ = ()

    def __new__(
        cls, time: datetime, kind: str, warehouse: str, sku: str, quantity: int
    ) -> StockChange:
        return new_tuple(cls, (to_ticks(time), kind, warehouse, sku, quantity))

    kind = property(itemgetter(1))
    warehouse = property(itemgetter(2))
    sku = property(itemgetter(3))
    quantity = property(itemgetter(4))

    @property
    def time(self) -> datetime:
        return to_datetime(self[0])


class Shipment(tuple):
    """The fields (order, warehouse, arrival in ticks)."""

    __slots__ = ()

    order = property(itemgetter(0))
    warehouse = property(itemgetter(1))

    @property
    def arrival(self) -> datetime:
        return to_datetime(self[2])

    @property
    def delay(self) -> timedelta:
        """Return how late the order arrives, which is negative if it arrives early."""
        return (self[2] - self.order[0] - self.order.service.promise) * TICK


class WaitingOrder:
    __slots__ = ("held", "missing", "order")

    def __init__(self, order: Order) -> None:
        self.order = order
        self.missing = dict(order.lines)  # only products that are still missing
        self.held: Counter[str] = Counter()  # units reserved while the order waits


class Warehouse:
    __slots__ = (
        "busy_until", "free", "id", "moved", "place", "position", "seconds_per_line", "waiting",
        "wanted",
    )  # fmt: skip

    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: Counter[str] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.position = 0  # in the routes of the orders, set by Simulation
        self.busy_until = LONG_AGO  # in ticks
        self.free: dict[str, int] = defaultdict(int, stock or ())  # units that aren't reserved
        self.moved = dict.fromkeys((*CHANGE_KINDS, "shipment"), 0)  # the sum of all movements
        self.waiting: dict[str, WaitingOrder] = {}  # by order id, the longest waiting first
        self.wanted: dict[str, dict[str, WaitingOrder]] = {}  # the same for each missing product

    @property
    def reserved(self) -> Counter[str]:
        units: Counter[str] = Counter()
        for waiting in self.waiting.values():
            units.update(waiting.held)
        return units

    @property
    def stock(self) -> Counter[str]:
        units = self.reserved
        units.update(self.free)
        return units

    def release(self, waiting: WaitingOrder) -> None:
        for sku, quantity in waiting.held.items():
            self.free[sku] += quantity

    def count_fillable(self, order: Order) -> int:
        left = order.service.units_left
        return sum(min(n, max(0, self.free[sku] - left)) for sku, n in order.lines)


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1 = radians(start[0])
    phi2 = radians(end[0])
    a = (
        sin((phi2 - phi1) / 2) ** 2
        + cos(phi1) * cos(phi2) * sin((radians(end[1]) - radians(start[1])) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def find_route(place: Place, starts: list[Place]) -> Route:
    distances = [distance_km(start, place) for start in starts]
    return tuple(sorted(range(len(starts)), key=distances.__getitem__)), tuple(distances)


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.by_position = list(warehouses.values())
        for position, warehouse in enumerate(self.by_position):
            warehouse.position = position
        self.order_ids: set[str] = set()
        self.movements: list[StockChange] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[float, str, Warehouse]] = []

    def handle(self, event: Event) -> None:
        now = event[0]
        if self.expirations and self.expirations[0][0] <= now:
            self.expire_reservations(now)
        if type(event) is StockChange:
            self.change_stock(event)
            return
        order_id = event[1]
        if order_id not in self.order_ids:
            self.order_ids.add(order_id)
            if event[6] is None:
                starts = [warehouse.place for warehouse in self.by_position]
                event = new_tuple(Order, (*event[:6], find_route(event.place, starts)))
            if not self.ship_from_best(event, now):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: float) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        _, _, _, _, is_express, lines, (nearest_first, distances) = order
        service = EXPRESS if is_express else STANDARD
        km_per_backlog_minute = service.km_per_backlog_minute
        units_left = service.units_left
        by_position = self.by_position
        best = None
        best_cost = limit = 1e300
        for position in nearest_first:
            cost = distances[position]
            if cost > limit:
                break  # The others are even farther away.
            warehouse = by_position[position]
            backlog = warehouse.busy_until - now
            if backlog > 0:
                cost += backlog / MINUTE * km_per_backlog_minute
                if cost > limit:
                    continue
            free = warehouse.free
            for sku, quantity in lines:
                if free[sku] - quantity < units_left:
                    break
            else:
                if cost > best_cost - ROUNDING_KM and best is not None:
                    if (round(cost, 3), warehouse.id) > (round(best_cost, 3), best.id):
                        continue
                best = warehouse
                best_cost = cost
                limit = cost + ROUNDING_KM
        if best is None:
            return False
        self.ship(order, best, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, now: float) -> None:
        lines = order[5]
        warehouse_id = warehouse.id
        free = warehouse.free
        add_movement = self.movements.append
        units = 0
        for sku, quantity in lines:
            free[sku] -= quantity
            units += quantity
            add_movement(new_tuple(StockChange, (now, "shipment", warehouse_id, sku, -quantity)))
        warehouse.moved["shipment"] -= units
        start = warehouse.busy_until
        if start < now:
            start = now
        done = start + warehouse.seconds_per_line * len(lines) * SECOND
        warehouse.busy_until = done
        hours = order[6][1][warehouse.position] / TRUCK_KM_PER_HOUR
        arrival = done + round(hours * 60) * MINUTE
        self.shipments.append(new_tuple(Shipment, (order, warehouse_id, arrival)))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, order_id, _, _, _, lines, (_, distances) = order
        service = order.service

        def rank(position: int) -> tuple[int, float, str]:
            warehouse = self.by_position[position]
            backlog = max(warehouse.busy_until - now, 0) / MINUTE
            cost = round(distances[position] + backlog * service.km_per_backlog_minute, 3)
            return -warehouse.count_fillable(order), cost, warehouse.id

        warehouse = self.by_position[min(range(len(distances)), key=rank)]
        waiting = warehouse.waiting[order_id] = WaitingOrder(order)
        for sku, _ in lines:
            warehouse.wanted.setdefault(sku, {})[order_id] = waiting
        heappush(self.expirations, (now + service.patience, order_id, warehouse))
        for sku, _ in lines:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: float) -> None:
        """Reserve free units of a product for the waiting orders, the oldest first."""
        wanted = warehouse.wanted.get(sku)
        if not wanted:
            return
        free = warehouse.free
        for order_id, waiting in list(wanted.items()):
            missing = waiting.missing[sku]
            quantity = min(missing, free[sku] - waiting.order.service.units_left)
            if quantity > 0:
                free[sku] -= quantity
                waiting.held[sku] += quantity
                if quantity < missing:
                    waiting.missing[sku] = missing - quantity
                    continue
                del waiting.missing[sku], wanted[order_id]
                if not waiting.missing:
                    del warehouse.waiting[order_id]
                    warehouse.release(waiting)
                    self.ship(waiting.order, warehouse, now)

    def expire_reservations(self, now: float) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        expirations = self.expirations
        while expirations and expirations[0][0] <= now:
            expiration, order_id, warehouse = heappop(expirations)
            waiting = warehouse.waiting.pop(order_id, None)
            if waiting is not None:
                for sku in waiting.missing:
                    del warehouse.wanted[sku][order_id]
                warehouse.release(waiting)
                if not self.ship_from_best(waiting.order, expiration):
                    self.canceled.append(waiting.order)
                for sku in waiting.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        now, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        free = warehouse.free
        units = free[sku] + quantity
        if units < 0:
            quantity -= units
            change = new_tuple(StockChange, (now, kind, warehouse_id, sku, quantity))
            units = 0
        free[sku] = units
        warehouse.moved[kind] += quantity
        self.movements.append(change)
        if sku in warehouse.wanted:
            self.serve_waiting(warehouse, sku, now)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    zone = time.tzinfo
    if zone is UTC:
        return time
    return time.replace(tzinfo=UTC) if zone is None else time.astimezone(UTC)


class ScannerSettings:
    """What make_scanner has to know: the same settings as in json.loads."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = {
        "NaN": float("nan"), "Infinity": float("inf"), "-Infinity": float("-inf")
    }.__getitem__  # fmt: skip
    memo: dict[str, str] = {}


def intern_text(value: object) -> object:
    """Return the only copy of a product's name, which makes it faster to look up.

    Interned strings are interned again by marshal.loads. Other values are returned unchanged.
    """
    return sys.intern(value) if type(value) is str else value


def parse_odd_line(scan: Callable, line: str) -> object:
    """Return the value of a line that is broken, isn't an object, or has spaces around it."""
    line = line.strip(" \t")
    value, stop = scan(line, 0)
    if stop != len(line):
        raise ValueError("there is something after the value")
    return value


def parse_lines(
    data: bytes, starts: dict[str, Place], shared: dict, routes: dict[Place, Route]
) -> tuple[list[tuple], int]:
    """Return the fields of the events in the order of their time, and the number of bad lines.

    Equal products, lines and rankings become one object: marshal sends it only once. They are
    kept in `shared`, and the known routes in `routes`, for the next call.
    """
    text = data.decode()
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text and text[-1] != "\n":
        text += "\n"
    scan = make_scanner(ScannerSettings)
    places = list(starts.values())

    def share_pair(pair: tuple[str, int]) -> tuple[str, int]:
        pair = intern_text(pair[0]), pair[1]
        return share(pair, pair)

    share = shared.setdefault
    events: list[tuple] = []
    malformed = 0
    begin, text_end = 0, len(text)
    while begin < text_end:
        end = text.index("\n", begin)
        try:
            if text[begin] == "{":
                record, stop = scan(text, begin)
            else:
                stop = -1
            if stop != end:
                record = parse_odd_line(scan, text[begin:end])
            kind = record["type"]
            if kind == "order":
                lines = record["lines"]
                if len(lines) == 1:
                    line = lines[0]
                    pair = line["sku"], int(line["quantity"])
                    valid = pair[1] > 0
                    lines = (shared.get(pair) or share_pair(pair),)
                else:
                    units: dict[str, int] = {}
                    for line in lines:
                        sku = line["sku"]
                        units[sku] = units.get(sku, 0) + int(line["quantity"])
                    valid = units and min(units.values()) > 0
                    lines = tuple([shared.get(pair) or share_pair(pair) for pair in units.items()])
                order_id = record["id"]
                if not order_id or not valid:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                ticks = to_ticks(parse_time(record["time"]))
                customer = record.get("customer") or "(unknown)"
                if type(customer) is str:
                    customer = share(customer, customer)
                place = float(record["latitude"]), float(record["longitude"])
                route = routes.get(place)
                if route is None:
                    ranking, distances = find_route(place, places)
                    route = routes[place] = share(ranking, ranking), distances
                is_express = bool(record.get("express"))
                events.append((ticks, order_id, customer, place, is_express, lines, route))
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in starts or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                ticks = to_ticks(parse_time(record["time"]))
                events.append((ticks, kind, warehouse, record["sku"], quantity))
        except (StopIteration, KeyError, TypeError, ValueError):
            malformed += 1
        begin = end + 1
    events.sort(key=itemgetter(0))
    return events, malformed


def split_lines(data: bytes | mmap) -> list[slice]:
    """Split the data after line ends into parts that grow up to MAX_PART_BYTES."""
    parts = []
    size = FIRST_PART_BYTES
    begin = 0
    while begin < len(data):
        end = data.find(b"\n", begin + size) + 1 or len(data)
        parts.append(slice(begin, end))
        begin = end
        size = min(size * 5 // 4, MAX_PART_BYTES)
    return parts


def parse_parts(
    data: bytes | mmap, parts: list[slice], starts: dict[str, Place]
) -> Iterator[tuple[list[tuple], int]]:
    """Return what parse_lines returns for each part, in their order."""
    shared: dict[object, object] = {}
    routes: dict[Place, Route] = {}
    for part in parts:
        yield parse_lines(data[part], starts, shared, routes)


def start_parser(
    data: bytes | mmap, parts: list[slice], starts: dict[str, Place]
) -> tuple[int, BufferedReader]:
    """Return the id of a new process that parses the parts, and the pipe with its results."""
    receiver, sender = os.pipe()
    process = os.fork()
    if process == 0:  # the new process, which must never return from here
        try:
            os.close(receiver)
            with open(sender, "wb") as pipe:
                for result in parse_parts(data, parts, starts):
                    message = marshal.dumps(result)
                    pipe.write(len(message).to_bytes(SIZE_BYTES))
                    pipe.write(message)
                    pipe.flush()
        except BaseException:
            sys.excepthook(*sys.exc_info())
            os._exit(1)
        os._exit(0)
    os.close(sender)
    fcntl(receiver, F_SETPIPE_SZ, 1 << 20)  # so that the parser rarely has to wait
    return process, open(receiver, "rb")


def parse_in_parallel(
    data: bytes | mmap, parts: list[slice], starts: dict[str, Place]
) -> Iterator[tuple[list[tuple], int]]:
    """Do the same as parse_parts, in other processes that take turns."""
    parsers = [start_parser(data, parts[number::PARSERS], starts) for number in range(PARSERS)]
    for number in range(len(parts)):
        pipe = parsers[number % PARSERS][1]
        size = int.from_bytes(pipe.read(SIZE_BYTES))
        yield marshal.loads(pipe.read(size))  # much faster than marshal.load
    for process, _ in parsers:
        if os.waitpid(process, 0)[1] != 0:
            sys.exit("A process that reads the events has failed.")


def read_events(
    path: str,
    warehouses: dict[str, Warehouse],
    preview: Callable[[list[Event]], None] | None = None,
) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines.

    Each part of the file is passed to `preview` as soon as it is parsed.
    """
    with open(path, "rb") as file:
        # Mapped into memory, so that the parsers can read their parts at the same time.
        is_empty = os.fstat(file.fileno()).st_size == 0
        data = b"" if is_empty else mmap(file.fileno(), 0, access=ACCESS_READ)
    parts = split_lines(data)
    starts = {warehouse.id: warehouse.place for warehouse in warehouses.values()}
    parse = parse_in_parallel if len(parts) >= PARSERS else parse_parts
    events: list[Event] = []
    malformed = 0
    for rows, bad_lines in parse(data, parts, starts):
        part = [new_tuple(Order if len(row) == 7 else StockChange, row) for row in rows]
        events += part
        malformed += bad_lines
        if preview:
            preview(part)
    events.sort(key=itemgetter(0))  # stable, so that events of the same time stay in their order
    return events, malformed


class EarlyReplay:
    """Simulates events before all of them are known, as long as none arrives too late."""

    def __init__(self, simulation: Simulation) -> None:
        self.simulation = simulation
        self.pending: list[Event] = []  # in the order of their time
        self.handled_until = LONG_AGO
        self.failed = False

    def add(self, events: list[Event]) -> None:
        """Take the next events of the file, sorted by time, and handle those that are due."""
        if self.failed or not events:
            return
        if events[0][0] < self.handled_until:
            self.failed = True
            return
        pending = self.pending
        pending += events
        pending.sort(key=itemgetter(0))
        due = bisect_right(pending, pending[-1][0] - EXPECTED_DISORDER, key=itemgetter(0))
        if due:
            self.handled_until = pending[due - 1][0]
            self.pending = pending[due:]
            self.handle(pending[:due])

    def handle(self, events: list[Event]) -> None:
        handle = self.simulation.handle
        for event in events:
            handle(event)


def read_rows(path: str) -> tuple[dict[str, int], list[list[str]]]:
    """Return the position of each column, and the rows of a CSV file."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        header, *rows = csv_reader(file)
    return {name: position for position, name in enumerate(header)}, rows


def read_warehouses(folder: str) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses: dict[str, Warehouse] = {}
    columns, rows = read_rows(f"{folder}/warehouses.csv")
    for row in filter(None, rows):
        place = float(row[columns["latitude"]]), float(row[columns["longitude"]])
        name = row[columns["id"]]
        warehouses[name] = Warehouse(name, place, int(row[columns["seconds_per_line"]]))
    columns, rows = read_rows(f"{folder}/stock.csv")
    name_column, sku_column = columns["warehouse"], columns["sku"]
    quantity_column = columns["quantity"]
    width = len(columns)
    for row in filter(None, rows):
        if len(row) < width:
            row += [None] * (width - len(row))
        quantity = row[quantity_column]
        if quantity and quantity.isdecimal() and row[name_column] in warehouses:
            warehouses[row[name_column]].free[intern_text(row[sku_column])] += int(quantity)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    promises = STANDARD.promise, EXPRESS.promise  # by the field is_express
    late = [
        (order[0] + promises[order[4]] - arrival, order[1], shipment)
        for shipment in simulation.shipments
        for order, _, arrival in (shipment,)
        if arrival - order[0] > promises[order[4]]
    ]
    late.sort(key=itemgetter(0, 1))
    waiting = sum(len(warehouse.waiting) for warehouse in simulation.warehouses.values())
    lines = [
        f"Orders: {len(simulation.shipments)} shipped, {len(late)} of them late, "
        f"{len(simulation.canceled)} canceled, {waiting} still waiting",
        "Late orders",
    ]
    for delay, order_id, shipment in late[:ROWS_SHOWN]:
        customer, minutes = shipment.order.customer, int(-delay // MINUTE)
        lines.append(f"  {order_id} | {customer} | {shipment.warehouse} | {minutes} min late")
    return lines


def median(numbers: list[float]) -> float:
    """Do the same as statistics.median, which takes long to import."""
    numbers.sort()
    middle = len(numbers) // 2
    if len(numbers) % 2:
        return numbers[middle]
    return (numbers[middle - 1] + numbers[middle]) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    minutes: dict[str, list[float]] = {name: [] for name in simulation.warehouses}
    for order, warehouse_id, arrival in simulation.shipments:
        minutes[warehouse_id].append((arrival - order[0]) / MINUTE)
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{kind} {units:+}" for kind, units in warehouse.moved.items())
        durations = minutes[warehouse_id]
        typical = f"{median(durations):.0f} min" if durations else "-"
        lines.append(f"  {warehouse_id}: {len(durations)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[StockChange]) -> list[str]:
    units: dict[float, int] = {}
    begin = 0
    while begin < len(movements):  # The movements are in the order of their time.
        hour = movements[begin][0] // HOUR
        end = bisect_left(movements, (hour + 1) * HOUR, begin, key=itemgetter(0))
        units[hour] = sum(map(abs, map(itemgetter(4), movements[begin:end])))
        begin = end
    busiest = sorted(units.items(), key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    return [
        "Busiest hours",
        *(f"  {to_datetime(hour * HOUR):%Y-%m-%d %H:%M}: {n} units" for hour, n in busiest),
    ]


def main() -> None:
    gc.disable()  # There are many objects, but no cycles worth collecting.
    folder = sys.argv[1]
    simulation = Simulation(read_warehouses(folder))
    replay = EarlyReplay(simulation)
    events, malformed = read_events(
        f"{folder}/events.jsonl", simulation.warehouses, preview=replay.add
    )
    if replay.failed:
        simulation = Simulation(read_warehouses(folder))
        EarlyReplay(simulation).handle(events)
    else:
        replay.handle(replay.pending)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # Skip the release of all objects, which takes time and has no effect.


if __name__ == "__main__":
    main()

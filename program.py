"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The program is written for speed. Several processes parse the events, and compute the distances
from each customer to all warehouses. They send columns of plain values to the main process, which
replays the events one after the other.
"""

# csv, json, dataclasses, statistics and pathlib would take longer to import than some steps of the
# program take to run. `_csv` and `_json` are the C parts of csv and json, without their `re`.
import gc
import marshal
import os
import sys
from _csv import reader as csv_reader
from _json import make_scanner
from bisect import bisect_right
from collections import Counter, namedtuple
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from itertools import repeat
from math import asin, cos, pi, sin, sqrt
from operator import attrgetter, itemgetter, sub

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
RADIANS_PER_DEGREE = pi / 180
MINUTE = timedelta(minutes=1)
NO_TIME = timedelta()
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
ROUNDING_KM = 0.002  # costs that differ by more than this also differ after rounding
PROCESSES = 4
BYTES_WORTH_A_PROCESS = 100_000
# The main process gets less to parse, since it also has to collect the results of the others.
MAIN_SHARE = 0.20

type Place = tuple[float, float]  # latitude and longitude in degrees
type Route = tuple[float, str, int]  # distance in km, id of the warehouse, minutes by truck
type Event = Order | StockChange


class Service:
    """The rules for one kind of shipping."""

    __slots__ = ("km_per_backlog_minute", "patience", "promise", "units_left")

    def __init__(
        self,
        promise: timedelta,  # from the order to its arrival
        patience: timedelta,  # how long an order waits for missing units
        km_per_backlog_minute: float,  # how much farther we drive to avoid a minute of backlog
        units_left: int,  # units of each product that such an order must leave in the warehouse
    ) -> None:
        self.promise = promise
        self.patience = patience
        self.km_per_backlog_minute = km_per_backlog_minute
        self.units_left = units_left


EXPRESS = Service(timedelta(hours=8), timedelta(minutes=30), 2.0, 0)
STANDARD = Service(timedelta(hours=24), timedelta(minutes=90), 0.5, 2)
SERVICES = (STANDARD, EXPRESS)  # the index is whether the order is express


class Order:
    __slots__ = ("customer", "id", "lines", "place", "routes", "service", "time")

    def __init__(
        self,
        id: str,
        time: datetime,
        customer: str,
        place: Place,
        service: Service,
        lines: dict[str, int],  # units of each product; orders may share this, so don't change it
        routes: list[Route] | None = None,  # from all warehouses, if they are known already
    ) -> None:
        self.id = id
        self.time = time
        self.customer = customer
        self.place = place
        self.service = service
        self.lines = lines
        self.routes = routes

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Order):
            return NotImplemented
        fields = attrgetter("id", "time", "customer", "place", "service", "lines")
        return fields(self) == fields(other)

    __hash__ = None


# The simulation writes movements as plain tuples in this form, which are faster to create.
StockChange = namedtuple("StockChange", ("time", "kind", "warehouse", "sku", "quantity"))


class Shipment:
    __slots__ = ("arrival", "delay", "order", "warehouse")

    def __init__(self, order: Order, warehouse: str, arrival: datetime, delay: timedelta) -> None:
        self.order = order
        self.warehouse = warehouse
        self.arrival = arrival
        self.delay = delay  # negative if the order arrives early


class WaitingOrder:
    """An order that waits in a warehouse, and the units that are reserved for it."""

    __slots__ = ("held", "missing", "order")

    def __init__(self, order: Order) -> None:
        self.order = order
        self.held: dict[str, int] = {}
        self.missing = sum(order.lines.values())


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: dict[str, int] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.time_per_line = timedelta(seconds=seconds_per_line)
        self.busy_until = datetime.min.replace(tzinfo=UTC)
        self.unreserved: dict[str, int] = dict(stock or {})  # what is in stock and not reserved
        self.reserved: dict[str, int] = Counter()
        self.waiting: dict[str, WaitingOrder] = {}
        # the same waiting orders, for each product that they contain, the longest waiting first
        self.waiting_for: dict[str, dict[str, WaitingOrder]] = {}

    @property
    def stock(self) -> Counter[str]:
        stock = Counter(self.unreserved)
        stock.update(self.reserved)
        return stock

    def count_fillable(self, order: Order) -> int:
        units_left = order.service.units_left
        unreserved = self.unreserved
        fillable = 0
        for sku, quantity in order.lines.items():
            available = unreserved.get(sku, 0) - units_left
            if available > 0:
                fillable += quantity if quantity < available else available
        return fillable


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    latitude1, longitude1 = start
    latitude2, longitude2 = end
    phi1 = latitude1 * RADIANS_PER_DEGREE
    phi2 = latitude2 * RADIANS_PER_DEGREE
    half_lambda = (longitude2 * RADIANS_PER_DEGREE - longitude1 * RADIANS_PER_DEGREE) / 2
    a = sin((phi2 - phi1) / 2) ** 2 + cos(phi1) * cos(phi2) * sin(half_lambda) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def find_routes(place: Place, warehouses: dict[str, Warehouse]) -> list[Route]:
    """Return the routes from all warehouses to a place, the shortest first."""
    routes = []
    for warehouse in warehouses.values():
        distance = distance_km(warehouse.place, place)
        routes.append((distance, warehouse.id, round(distance / TRUCK_KM_PER_HOUR * 60)))
    routes.sort()
    return routes


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.order_ids: set[str] = set()
        self.movements: list[StockChange] = []  # in the order of time
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[datetime, str, str]] = []

    def handle(self, event: Event) -> None:
        now = event.time
        if self.expirations and self.expirations[0][0] <= now:
            self.expire_reservations(now)
        if isinstance(event, StockChange):
            self.change_stock(event)
        elif event.id not in self.order_ids:
            self.order_ids.add(event.id)
            if event.routes is None:
                event.routes = find_routes(event.place, self.warehouses)
            if not self.ship_from_best(event, now):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: datetime) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        service = order.service
        units_left = service.units_left
        lines = order.lines.items()
        best = None
        best_cost = limit = float("inf")
        for route in order.routes:
            distance, warehouse_id, _ = route
            if distance > limit:
                break  # The rest is even farther away, and a backlog only adds to the cost.
            warehouse = self.warehouses[warehouse_id]
            unreserved = warehouse.unreserved
            for sku, quantity in lines:
                if unreserved.get(sku, 0) - units_left < quantity:
                    break
            else:
                cost = distance
                if warehouse.busy_until > now:
                    backlog = (warehouse.busy_until - now) / MINUTE
                    cost += backlog * service.km_per_backlog_minute
                # Rounding is slow, and only matters if the costs are nearly the same.
                if best is None or cost < best_cost - ROUNDING_KM:
                    is_better = True
                elif cost > limit:
                    is_better = False
                else:
                    is_better = (round(cost, 3), warehouse_id) < (round(best_cost, 3), best.id)
                if is_better:
                    best, best_route, best_cost = warehouse, route, cost
                    limit = cost + ROUNDING_KM
        if best is None:
            return False
        self.ship(order, best, best_route[2], now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, truck_minutes: int, now: datetime) -> None:
        """Ship units that aren't reserved."""
        warehouse_id = warehouse.id
        unreserved = warehouse.unreserved
        lines = order.lines
        for sku, quantity in lines.items():
            unreserved[sku] -= quantity
            self.movements.append((now, "shipment", warehouse_id, sku, -quantity))
        start = warehouse.busy_until
        if start < now:
            start = now
        warehouse.busy_until = done = start + warehouse.time_per_line * len(lines)
        arrival = done + MINUTE * truck_minutes
        delay = arrival - order.time - order.service.promise
        self.shipments.append(Shipment(order, warehouse_id, arrival, delay))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, service = order.time, order.service

        def rank(route: Route) -> tuple[int, float, str]:
            distance, warehouse_id, _ = route
            warehouse = self.warehouses[warehouse_id]
            backlog = max(warehouse.busy_until - now, NO_TIME) / MINUTE
            cost = round(distance + backlog * service.km_per_backlog_minute, 3)
            return -warehouse.count_fillable(order), cost, warehouse_id

        warehouse = self.warehouses[min(order.routes, key=rank)[1]]
        waiting = WaitingOrder(order)
        warehouse.waiting[order.id] = waiting
        heappush(self.expirations, (now + service.patience, order.id, warehouse.id))
        # Nothing is left that an order that has waited longer could use, so this one gets it all.
        for sku in order.lines:
            warehouse.waiting_for.setdefault(sku, {})[order.id] = waiting
            self.hold(warehouse, waiting, sku)

    def hold(self, warehouse: Warehouse, waiting: WaitingOrder, sku: str) -> None:
        """Reserve the available units of a product for an order, as far as it needs them."""
        order = waiting.order
        missing = order.lines[sku] - waiting.held.get(sku, 0)
        quantity = min(missing, warehouse.unreserved.get(sku, 0) - order.service.units_left)
        if quantity > 0:
            waiting.held[sku] = waiting.held.get(sku, 0) + quantity
            waiting.missing -= quantity
            warehouse.unreserved[sku] -= quantity
            warehouse.reserved[sku] += quantity

    def release(self, warehouse: Warehouse, waiting: WaitingOrder) -> None:
        """End the waiting of an order, and the reservation of its units."""
        order = waiting.order
        del warehouse.waiting[order.id]
        for sku in order.lines:
            del warehouse.waiting_for[sku][order.id]
        for sku, quantity in waiting.held.items():
            warehouse.reserved[sku] -= quantity
            warehouse.unreserved[sku] += quantity

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: datetime) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        all_waiting = warehouse.waiting_for.get(sku)
        if not all_waiting:
            return
        for waiting in list(all_waiting.values()):
            if warehouse.unreserved.get(sku, 0) <= 0:
                break
            self.hold(warehouse, waiting, sku)
            if not waiting.missing:
                self.release(warehouse, waiting)
                order = waiting.order
                minutes = next(route[2] for route in order.routes if route[1] == warehouse.id)
                self.ship(order, warehouse, minutes, now)

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            waiting = warehouse.waiting.get(order_id)
            if waiting is not None:
                self.release(warehouse, waiting)
                if not self.ship_from_best(waiting.order, expiration):
                    self.canceled.append(waiting.order)
                for sku in waiting.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        time, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        unreserved = warehouse.unreserved.get(sku, 0)
        if quantity < -unreserved:
            quantity = -unreserved
            change = (time, kind, warehouse_id, sku, quantity)
        warehouse.unreserved[sku] = unreserved + quantity
        self.movements.append(change)
        if quantity > 0:
            self.serve_waiting(warehouse, sku, time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    if time.tzinfo is UTC:
        return time
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


class JsonOptions:
    """What the scanner of the json module needs to know, with the values of json.loads."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": -float("inf")}.get


def parse_events(data: bytes, warehouses: dict[str, Warehouse]) -> tuple:
    """Parse whole lines of the file, and return their events sorted by time.

    The result can be sent to another process with marshal, which is faster than pickle, but knows
    only built-in types. It holds the number of malformed lines, for each event whether it is an
    order, and the columns of the orders and of the stock changes. Equal values are made the same
    object where that is cheap, because marshal writes and reads an object only once.
    """
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    texts = data.decode().split("\n")
    if not texts[-1]:
        texts.pop()  # the end of the last line, and not another one
    scan = make_scanner(JsonOptions)
    malformed = 0
    events = []
    names: dict[str, str] = {}
    single_lines: dict[tuple[str, int], dict[str, int]] = {}
    places: dict[Place, tuple[Place, list[Route]]] = {}
    for text in texts:
        try:
            try:
                record, end = scan(text, 0)
            except StopIteration:
                end = -1
            if end != len(text):
                text = text.strip(" \t\n\r")
                record, end = scan(text, 0)
                if end != len(text):
                    raise ValueError("something follows the JSON value")
            kind = record["type"]
            if kind == "order":
                order_lines = record["lines"]
                if len(order_lines) == 1:
                    line = order_lines[0]
                    key = line["sku"], int(line["quantity"])
                    lines = single_lines.get(key)
                    if lines is None:
                        sku, quantity = key
                        lines = single_lines[key] = {names.setdefault(sku, sku): quantity}
                else:
                    lines = {}
                    for line in order_lines:
                        sku = line["sku"]
                        sku = names.setdefault(sku, sku)
                        lines[sku] = lines.get(sku, 0) + int(line["quantity"])
                order_id = record["id"]
                if not order_id or not lines or min(lines.values()) <= 0:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                time_text = record["time"]
                time = parse_time(time_text)
                place = float(record["latitude"]), float(record["longitude"])
                known = places.get(place)
                if known is None:
                    known = places[place] = place, find_routes(place, warehouses)
                place, routes = known
                customer = record.get("customer") or "(unknown)"
                is_express = bool(record.get("express"))
                fields = order_id, time_text, customer, place, is_express, lines, routes
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                time_text, sku = record["time"], record["sku"]
                time = parse_time(time_text)
                sku = names.setdefault(sku, sku)
                fields = time_text, kind, names.setdefault(warehouse, warehouse), sku, quantity
        except (KeyError, TypeError, ValueError, StopIteration):
            malformed += 1
        else:
            events.append((time, kind == "order", fields))
    events.sort(key=itemgetter(0))
    are_orders = [is_order for _, is_order, _ in events]
    orders = [fields for _, is_order, fields in events if is_order]
    changes = [fields for _, is_order, fields in events if not is_order]
    return malformed, are_orders, list(zip(*orders)), list(zip(*changes))


def build_events(
    are_orders: list[bool], orders: list[tuple], changes: list[tuple]
) -> list[Event]:
    """Make the objects for the columns that parse_events returns."""
    next_order = next_change = None
    if orders:
        ids, times, customers, places, are_express, lines, routes = orders
        services = map(SERVICES.__getitem__, are_express)
        next_order = map(
            Order, ids, map(parse_time, times), customers, places, services, lines, routes
        ).__next__
    if changes:
        times, *columns = changes
        next_change = map(StockChange, map(parse_time, times), *columns).__next__
    return [next_order() if is_order else next_change() for is_order in are_orders]


def split_file(file: int, size: int) -> list[int]:
    """Return the offsets at which the parts for the processes start and end."""
    if size < PROCESSES * BYTES_WORTH_A_PROCESS:
        return [0, size]
    offsets = [0]
    for number in range(PROCESSES - 1):
        offset = int(size * (MAIN_SHARE + (1 - MAIN_SHARE) * number / (PROCESSES - 1)))
        offset = max(offset, offsets[-1])
        while block := os.pread(file, 65536, offset):  # Go on to the end of the line.
            end = block.find(b"\n") + 1
            offset += end or len(block)
            if end:
                break
        offsets.append(offset)
    return [*offsets, size]


def read_part(file: int, start: int, end: int) -> bytes:
    blocks = []
    while start < end and (block := os.pread(file, end - start, start)):
        blocks.append(block)
        start += len(block)
    return b"".join(blocks)


def start_parser(file: int, start: int, end: int, warehouses: dict[str, Warehouse]) -> tuple[int, int]:
    """Parse a part of the file in a new process. Return its id, and the pipe with the result."""
    receiver, sender = os.pipe()
    process = os.fork()  # No threads are running, and a fork starts faster than anything else.
    if process:
        os.close(sender)
        return process, receiver
    status = 1
    try:
        with open(sender, "wb", buffering=0) as pipe:
            result = memoryview(marshal.dumps(parse_events(read_part(file, start, end), warehouses)))
            while result:
                result = result[pipe.write(result) :]
        status = 0
    except BaseException as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr, flush=True)
    finally:
        os._exit(status)  # without the cleanup, which belongs to the main process


def read_events(path: str, warehouses: dict[str, Warehouse]) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    file = os.open(path, os.O_RDONLY)
    offsets = split_file(file, os.fstat(file).st_size)
    parsers = [
        start_parser(file, start, end, warehouses)
        for start, end in zip(offsets[1:], offsets[2:])
    ]
    malformed, *columns = parse_events(read_part(file, 0, offsets[1]), warehouses)
    os.close(file)
    events = build_events(*columns)
    for process, receiver in parsers:
        with open(receiver, "rb", buffering=0) as pipe:
            result = pipe.readall()
        _, status = os.waitpid(process, 0)
        if status:
            raise RuntimeError("a process that parses events has failed")
        malformed_there, *columns = marshal.loads(result)
        malformed += malformed_there
        events += build_events(*columns)
    # The parts are sorted already, which makes this fast. Equal times stay in the order of the file.
    events.sort(key=attrgetter("time"))
    return events, malformed


def read_rows(path: str, *names: str) -> list[list[str | None]]:
    """Return the named columns of a CSV file. Cells that are missing at the end are None."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = csv_reader(file)
        header = next(rows, [])
        positions = {name: position for position, name in enumerate(header)}
        width = len(header)
        result = []
        for row in rows:
            if row:
                if len(row) < width:
                    row += repeat(None, width - len(row))
                result.append([row[positions[name]] for name in names])
    return result


def read_warehouses(folder: str) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses: dict[str, Warehouse] = {}
    for warehouse_id, latitude, longitude, seconds_per_line in read_rows(
        os.path.join(folder, "warehouses.csv"), "id", "latitude", "longitude", "seconds_per_line"
    ):
        place = float(latitude), float(longitude)
        warehouses[warehouse_id] = Warehouse(warehouse_id, place, int(seconds_per_line))
    for warehouse_id, sku, quantity in read_rows(
        os.path.join(folder, "stock.csv"), "warehouse", "sku", "quantity"
    ):
        if warehouse_id in warehouses and quantity and quantity.isdecimal():
            stock = warehouses[warehouse_id].unreserved
            stock[sku] = stock.get(sku, 0) + int(quantity)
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
    durations.sort()
    middle = len(durations) // 2
    if len(durations) % 2:
        return durations[middle] / MINUTE
    return (durations[middle - 1] / MINUTE + durations[middle] / MINUTE) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    durations: dict[str, list[timedelta]] = {name: [] for name in simulation.warehouses}
    for shipment in simulation.shipments:
        durations[shipment.warehouse].append(shipment.arrival - shipment.order.time)
    units: Counter[tuple[str, str]] = Counter()
    for _, kind, warehouse_id, _, quantity in simulation.movements:
        units[warehouse_id, kind] += quantity
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{k} {units[warehouse_id, k]:+}" for k in (*CHANGE_KINDS, "shipment"))
        taken = durations[warehouse_id]
        typical = f"{median_minutes(taken):.0f} min" if taken else "-"
        lines.append(f"  {warehouse_id}: {len(taken)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[StockChange]) -> list[str]:
    """Return the hours with the most units. The movements must be in the order of time."""
    quantities = [movement[4] for movement in movements]
    units: list[tuple[int, datetime]] = []  # negative, to sort the largest number first
    start = 0
    while start < len(movements):
        hour = movements[start][0].replace(minute=0, second=0, microsecond=0)
        last = hour.replace(minute=59, second=59, microsecond=999_999)
        end = bisect_right(movements, last, lo=start, key=itemgetter(0))
        units.append((-sum(map(abs, quantities[start:end])), hour))
        start = end
    units.sort()
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {-n} units" for n, hour in units[:ROWS_SHOWN])]


def main() -> None:
    gc.disable()  # The program ends soon, and makes no cycles worth collecting.
    folder = sys.argv[1]
    simulation = Simulation(read_warehouses(folder))
    events, malformed = read_events(os.path.join(folder, "events.jsonl"), simulation.warehouses)
    for event in events:
        simulation.handle(event)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # Freeing several hundred thousand objects one by one would take a while.


if __name__ == "__main__":
    main()

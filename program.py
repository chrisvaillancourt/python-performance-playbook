"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

The program is written for speed. Several processes parse the events, and compute the distances
from each customer to all warehouses. They send columns of plain values to the main process, which
replays the events one after the other, and starts with that while the others still parse the rest.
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
from fcntl import F_SETPIPE_SZ, fcntl
from heapq import heappop, heappush
from itertools import repeat
from math import asin, cos, pi, sin, sqrt
from operator import attrgetter, itemgetter

# only for type hints, which are never evaluated here
lazy from collections.abc import Iterator
lazy from typing import BinaryIO

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
RADIANS_PER_DEGREE = pi / 180
MINUTE = timedelta(minutes=1)
NO_TIME = timedelta()
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
ROUNDING_KM = 0.002  # costs that differ by more than this also differ after rounding
PARSERS = 3  # processes that parse events, next to the main process
PART_BYTES = 200_000  # how much of the file they parse at a time
PIPE_BYTES = 1 << 20  # the most that Linux allows by default
# The events are replayed while the rest of the file is still read. An event may stand in the file
# this much behind later ones. If there is a larger delay, the replay has to start again.
HOLD_BACK = timedelta(minutes=20)
EARLIEST = datetime.min.replace(tzinfo=UTC)

type Place = tuple[float, float]  # latitude and longitude in degrees
type Routes = tuple[tuple[float, ...], tuple[str, ...]]  # distances in km, ids of the warehouses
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
        routes: Routes | None = None,  # from all warehouses, if they are known already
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


class WorkTimes(dict):
    """The time that a warehouse works on an order, by its number of lines.

    Looking up a timedelta is several times faster than a multiplication with one.
    """

    def __init__(self, seconds_per_line: int) -> None:
        self.seconds_per_line = seconds_per_line

    def __missing__(self, line_count: int) -> timedelta:
        time = self[line_count] = timedelta(seconds=self.seconds_per_line * line_count)
        return time


TRUCK_TIMES = WorkTimes(60)  # the same for a number of minutes


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: dict[str, int] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.work_times = WorkTimes(seconds_per_line)
        self.busy_until = EARLIEST
        self.unreserved: dict[str, int] = dict(stock or {})  # what is in stock and not reserved
        self.reserved: dict[str, int] = Counter()
        self.units_changed = dict.fromkeys(CHANGE_KINDS, 0)
        self.units_shipped = 0
        self.minutes: list[float] = []  # from the order to its arrival, for each shipment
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


def find_routes(place: Place, warehouses: dict[str, Warehouse]) -> Routes:
    """Return the routes from all warehouses to a place, the shortest first."""
    routes = [(distance_km(w.place, place), w.id) for w in warehouses.values()]
    routes.sort()
    return tuple(zip(*routes))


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
        warehouses = self.warehouses
        distances, warehouse_ids = order.routes

        # Most orders go to the nearest warehouse. Often the next one is too far to be compared.
        warehouse = warehouses[warehouse_ids[0]]
        unreserved = warehouse.unreserved
        for sku, quantity in lines:
            if unreserved.get(sku, 0) - units_left < quantity:
                break
        else:
            cost = distance = distances[0]
            if warehouse.busy_until > now:
                backlog = (warehouse.busy_until - now) / MINUTE
                cost += backlog * service.km_per_backlog_minute
            if len(distances) == 1 or distances[1] > cost + ROUNDING_KM:
                self.ship(order, warehouse, distance, now)
                return True

        best = None
        best_cost = limit = float("inf")
        for distance, warehouse_id in zip(distances, warehouse_ids):
            if distance > limit:
                break  # The rest is even farther away, and a backlog only adds to the cost.
            warehouse = warehouses[warehouse_id]
            unreserved = warehouse.unreserved
            for sku, quantity in lines:
                if unreserved.get(sku, 0) - units_left < quantity:
                    break
            else:
                cost = distance
                if warehouse.busy_until > now:
                    backlog = (warehouse.busy_until - now) / MINUTE
                    cost += backlog * service.km_per_backlog_minute
                    if cost > limit:
                        continue
                # Rounding is slow, and only matters if the costs are nearly the same.
                if (
                    best is None
                    or cost < best_cost - ROUNDING_KM
                    or (round(cost, 3), warehouse_id) < (round(best_cost, 3), best.id)
                ):
                    best, best_distance, best_cost = warehouse, distance, cost
                    limit = cost + ROUNDING_KM
        if best is None:
            return False
        self.ship(order, best, best_distance, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, distance: float, now: datetime) -> None:
        """Ship units that aren't reserved."""
        warehouse_id = warehouse.id
        unreserved = warehouse.unreserved
        lines = order.lines
        movements = self.movements
        units = 0
        for sku, quantity in lines.items():
            unreserved[sku] -= quantity
            units += quantity
            movements.append((now, "shipment", warehouse_id, sku, -quantity))
        warehouse.units_shipped += units
        start = warehouse.busy_until
        if start < now:
            start = now
        warehouse.busy_until = done = start + warehouse.work_times[len(lines)]
        arrival = done + TRUCK_TIMES[round(distance / TRUCK_KM_PER_HOUR * 60)]
        duration = arrival - order.time
        warehouse.minutes.append(duration / MINUTE)
        delay = duration - order.service.promise
        self.shipments.append(Shipment(order, warehouse_id, arrival, delay))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, service = order.time, order.service

        distances, warehouse_ids = order.routes
        candidates = [self.warehouses[warehouse_id] for warehouse_id in warehouse_ids]
        fillable = [warehouse.count_fillable(order) for warehouse in candidates]
        most = max(fillable)
        ranks = []
        for distance, warehouse, units in zip(distances, candidates, fillable):
            if units == most:
                backlog = max(warehouse.busy_until - now, NO_TIME) / MINUTE
                cost = round(distance + backlog * service.km_per_backlog_minute, 3)
                ranks.append((cost, warehouse.id))
        warehouse = self.warehouses[min(ranks)[1]]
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
                distances, warehouse_ids = order.routes
                self.ship(order, warehouse, distances[warehouse_ids.index(warehouse.id)], now)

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
        warehouse.units_changed[kind] += quantity
        self.movements.append(change)
        if quantity > 0:
            self.serve_waiting(warehouse, sku, time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    if time.tzinfo is UTC:
        return time
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


def utc_text(text: str, time: datetime) -> str:
    """Return a text from which datetime.fromisoformat makes this time in UTC."""
    return text if text[-1] == "Z" else time.isoformat()


class JsonOptions:
    """What the scanner of the json module needs to know, with the values of json.loads."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float = float
    parse_int = int
    parse_constant = {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": -float("inf")}.get


class Memo:
    """Values that a process has met already. Equal ones are made the same object.

    marshal writes and reads an object only once, even if it is used in many places.
    """

    def __init__(self) -> None:
        self.names: dict[str, str] = {}
        self.single_lines: dict[tuple[str, int], dict[str, int]] = {}
        self.place_numbers: dict[Place, int] = {}
        self.orders_of_warehouses: dict[tuple[str, ...], tuple[str, ...]] = {}


def parse_events(data: bytes, warehouses: dict[str, Warehouse], memo: Memo) -> tuple:
    """Parse whole lines of the file, and return their events sorted by time.

    The result can be sent to another process with marshal, which is faster than pickle, but knows
    only built-in types. It holds the number of malformed lines, for each event whether it is an
    order, the columns of the orders and of the stock changes, and the places that are new in the
    memo with their routes. The orders have only the number of their place.
    """
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    raw_lines = data.split(b"\n")
    if not raw_lines[-1]:
        raw_lines.pop()  # the end of the last line, and not another one
    scan = make_scanner(JsonOptions)
    malformed = 0
    events = []
    names, single_lines, place_numbers = memo.names, memo.single_lines, memo.place_numbers
    new_places: list[Place] = []
    new_routes: list[Routes] = []
    # Most lines are pure ASCII. Alone they are decoded to compact strings, which scan faster.
    for text in map(bytes.decode, raw_lines):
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
                place_number = place_numbers.get(place)
                if place_number is None:
                    distances, warehouse_ids = find_routes(place, warehouses)
                    same_order = memo.orders_of_warehouses.setdefault(warehouse_ids, warehouse_ids)
                    place_number = place_numbers[place] = len(place_numbers)
                    new_places.append(place)
                    new_routes.append((distances, same_order))
                customer = record.get("customer") or "(unknown)"
                customer = names.setdefault(customer, customer)
                is_express = bool(record.get("express"))
                time_text = utc_text(time_text, time)
                fields = order_id, time_text, customer, place_number, is_express, lines
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                time_text, sku = record["time"], record["sku"]
                time = parse_time(time_text)
                sku = names.setdefault(sku, sku)
                time_text = utc_text(time_text, time)
                fields = time_text, kind, names.setdefault(warehouse, warehouse), sku, quantity
        except (KeyError, TypeError, ValueError, StopIteration):
            malformed += 1
        else:
            events.append((time, kind == "order", fields))
    events.sort(key=itemgetter(0))
    are_orders = [is_order for _, is_order, _ in events]
    orders = [fields for _, is_order, fields in events if is_order]
    changes = [fields for _, is_order, fields in events if not is_order]
    places = new_places, new_routes
    return malformed, are_orders, list(zip(*orders)), list(zip(*changes)), places


class EventBuilder:
    """Makes the events from what parse_events returned in one process."""

    def __init__(self) -> None:
        self.places: list[Place] = []
        self.routes: list[Routes] = []

    def build(
        self,
        are_orders: list[bool],
        orders: list[tuple],
        changes: list[tuple],
        new_places: tuple[list[Place], list[Routes]],
    ) -> list[Event]:
        self.places += new_places[0]
        self.routes += new_places[1]
        next_order = next_change = None
        if orders:
            ids, times, customers, place_numbers, are_express, lines = orders
            next_order = map(
                Order,
                ids,
                map(datetime.fromisoformat, times),
                customers,
                map(self.places.__getitem__, place_numbers),
                map(SERVICES.__getitem__, are_express),
                lines,
                map(self.routes.__getitem__, place_numbers),
            ).__next__
        if changes:
            times, *columns = changes
            rows = zip(map(datetime.fromisoformat, times), *columns)
            # This is what StockChange._make does, without a call of a Python function.
            next_change = map(tuple.__new__, repeat(StockChange), rows).__next__
        return [next_order() if is_order else next_change() for is_order in are_orders]


def split_file(file: int) -> list[tuple[int, int]]:
    """Return where the parts of the file start and end. Each consists of whole lines."""
    size = os.fstat(file).st_size
    parts = []
    start = 0
    while start < size:
        end = start + PART_BYTES
        while end < size:  # Go on to the end of the line.
            block = os.pread(file, 4096, end)
            line_end = block.find(b"\n") + 1
            if line_end:
                end += line_end
                break
            end += len(block)
        end = min(end, size)
        parts.append((start, end))
        start = end
    return parts


def read_part(file: int, start: int, end: int) -> bytes:
    blocks = []
    while start < end and (block := os.pread(file, end - start, start)):
        blocks.append(block)
        start += len(block)
    return b"".join(blocks)


def start_parser(
    file: int, parts: list[tuple[int, int]], warehouses: dict[str, Warehouse]
) -> tuple[int, BinaryIO]:
    """Parse parts of the file in a new process. Return its id, and the pipe with the results."""
    receiver, sender = os.pipe()
    process = os.fork()  # No threads are running, and a fork starts faster than anything else.
    if process:
        os.close(sender)
        return process, open(receiver, "rb")
    status = 1
    try:
        os.close(receiver)
        try:
            # With room for several results, this process can go on while the main one is busy.
            fcntl(sender, F_SETPIPE_SZ, PIPE_BYTES)
        except OSError:
            pass
        memo = Memo()
        with open(sender, "wb") as pipe:
            for start, end in parts:
                result = marshal.dumps(parse_events(read_part(file, start, end), warehouses, memo))
                pipe.write(len(result).to_bytes(8))
                pipe.write(result)
                pipe.flush()
        status = 0
    except BrokenPipeError:
        pass  # The main process doesn't need the rest.
    except BaseException as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr, flush=True)
    finally:
        os._exit(status)  # without the cleanup, which belongs to the main process


class EventReader:
    """Parses a file in several processes, which start at once and go on in the background."""

    def __init__(self, path: str, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.parsers: list[tuple[int, BinaryIO]] = []
        self.file = os.open(path, os.O_RDONLY)
        self.parts = split_file(self.file)
        if len(self.parts) > 1:
            # Each process gets every third part, so that the first parts are ready early.
            self.parsers = [
                start_parser(self.file, self.parts[number::PARSERS], warehouses)
                for number in range(PARSERS)
            ]

    def read_parts(self) -> Iterator[tuple[list[Event], int]]:
        """Yield the events of each part, sorted by time, and the number of malformed lines."""
        if not self.parsers:
            for start, end in self.parts:
                data = read_part(self.file, start, end)
                malformed, *columns = parse_events(data, self.warehouses, Memo())
                yield EventBuilder().build(*columns), malformed
            return
        builders = [EventBuilder() for _ in self.parsers]
        for number in range(len(self.parts)):
            _, pipe = self.parsers[number % PARSERS]
            result = pipe.read(int.from_bytes(pipe.read(8)))
            if not result:
                raise RuntimeError("a process that parses events has failed")
            malformed, *columns = marshal.loads(result)
            yield builders[number % PARSERS].build(*columns), malformed

    def close(self) -> None:
        """Stop the processes, and wait for their end."""
        os.close(self.file)
        for _, pipe in self.parsers:
            pipe.close()
        for process, _ in self.parsers:
            os.waitpid(process, 0)


def read_events(path: str, warehouses: dict[str, Warehouse]) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    events: list[Event] = []
    malformed = 0
    reader = EventReader(path, warehouses)
    for more_events, more_malformed in reader.read_parts():
        events += more_events
        malformed += more_malformed
    reader.close()
    events.sort(key=attrgetter("time"))  # Equal times stay in the order of the file.
    return events, malformed


def replay_while_reading(reader: EventReader, simulation: Simulation) -> tuple[int, int] | None:
    """Replay the events of a file that is roughly in the order of time, while it is read.

    Return the number of events and of malformed lines, or None if an event turned up too late.
    """
    get_time = attrgetter("time")
    count = malformed = 0
    replayed_until = EARLIEST
    pending: list[Event] = []  # sorted by time, and in the order of the file for equal times
    for events, more_malformed in reader.read_parts():
        malformed += more_malformed
        if not events:
            continue
        count += len(events)
        if events[0].time < replayed_until:
            return None
        pending += events
        pending.sort(key=get_time)
        horizon = max(pending[-1].time, EARLIEST + HOLD_BACK) - HOLD_BACK
        ready = bisect_right(pending, horizon, key=get_time)
        if ready:
            for event in pending[:ready]:
                simulation.handle(event)
            replayed_until = pending[ready - 1].time
            del pending[:ready]
    for event in pending:
        simulation.handle(event)
    return count, malformed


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


def read_empty_warehouses(folder: str) -> dict[str, Warehouse]:
    """Return the warehouses without their stock."""
    warehouses: dict[str, Warehouse] = {}
    for warehouse_id, latitude, longitude, seconds_per_line in read_rows(
        os.path.join(folder, "warehouses.csv"), "id", "latitude", "longitude", "seconds_per_line"
    ):
        place = float(latitude), float(longitude)
        warehouses[warehouse_id] = Warehouse(warehouse_id, place, int(seconds_per_line))
    return warehouses


def read_stock(folder: str, warehouses: dict[str, Warehouse]) -> None:
    """Add the stock at the start of the day to the warehouses."""
    # One string for each product in all warehouses is found faster, since it is in the CPU's cache.
    names: dict[str, str] = {}
    for warehouse_id, sku, quantity in read_rows(
        os.path.join(folder, "stock.csv"), "warehouse", "sku", "quantity"
    ):
        if warehouse_id in warehouses and quantity and quantity.isdecimal():
            stock = warehouses[warehouse_id].unreserved
            sku = names.setdefault(sku, sku)
            stock[sku] = stock.get(sku, 0) + int(quantity)


def read_warehouses(folder: str) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day."""
    warehouses = read_empty_warehouses(folder)
    read_stock(folder, warehouses)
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


def median(numbers: list[float]) -> float:
    numbers = sorted(numbers)
    middle = len(numbers) // 2
    if len(numbers) % 2:
        return numbers[middle]
    return (numbers[middle - 1] + numbers[middle]) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        units = warehouse.units_changed | {"shipment": -warehouse.units_shipped}
        moved = ", ".join(f"{kind} {number:+}" for kind, number in units.items())
        minutes = warehouse.minutes
        typical = f"{median(minutes):.0f} min" if minutes else "-"
        lines.append(f"  {warehouse_id}: {len(minutes)} orders, median {typical}")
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
    busiest = units[:ROWS_SHOWN]
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {-n} units" for n, hour in busiest)]


def main() -> None:
    gc.disable()  # The program ends soon, and makes no cycles worth collecting.
    folder = sys.argv[1]
    path = os.path.join(folder, "events.jsonl")
    warehouses = read_empty_warehouses(folder)
    reader = EventReader(path, warehouses)
    read_stock(folder, warehouses)  # The other processes don't need it, and have started already.
    simulation = Simulation(warehouses)
    counts = replay_while_reading(reader, simulation)
    reader.close()
    if counts is None:  # Start again, and sort all events first.
        simulation = Simulation(read_warehouses(folder))
        events, malformed = read_events(path, simulation.warehouses)
        for event in events:
            simulation.handle(event)
        counts = len(events), malformed
    report = ["Events: {}, and {} malformed".format(*counts), *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # Freeing several hundred thousand objects one by one would take a while.


if __name__ == "__main__":
    main()

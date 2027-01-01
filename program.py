"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: several processes parse the events and compute the distances, and send back
plain columns. The simulation runs in one process, looks at the near warehouses first, and starts
before all events are there: see `replay_while_reading`.
Modules that take long to import (dataclasses, typing, pathlib, statistics) are avoided.
"""

import csv
import gc
import json
import marshal
import os
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, namedtuple
from collections.abc import Callable, Iterator
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from fcntl import F_SETPIPE_SZ, fcntl
from heapq import heappop, heappush
from itertools import repeat
from math import asin, cos, inf, radians, sin, sqrt
from operator import attrgetter, itemgetter

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)
SECOND = 1_000_000  # Inside the simulation, times are integers, in microseconds since the epoch.
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
CHANGE_KINDS = ("delivery", "return", "correction")
MOVEMENT_KINDS = (*CHANGE_KINDS, "shipment")
ROWS_SHOWN = 10
ROUNDING_MARGIN = 0.002  # Costs that differ by more than this differ also when rounded.
PARSERS = 3  # processes, besides the one that simulates
SIGKILL = 9  # The module `signal` takes long to import.
PIPE_BYTES = 1 << 20  # the most that Linux allows
# A parsed part of this size fits into a pipe, so that no parser has to wait for the simulation.
# A file that isn't larger is parsed without other processes.
PART_BYTES = 400_000

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange
# The distances to all warehouses in ascending order, and the position of each of these warehouses
type Route = tuple[tuple[float, ...], tuple[int, ...]]


# The rules for one kind of shipping:
#   promise: from the order to its arrival, in microseconds
#   patience: how long an order waits for missing units
#   km_per_backlog_minute: how much farther we drive to avoid a minute of backlog
#   units_left: units of each product that such an order must leave in the warehouse
Service = namedtuple("Service", "promise patience km_per_backlog_minute units_left")

EXPRESS = Service(8 * HOUR, timedelta(minutes=30), 2.0, 0)
STANDARD = Service(24 * HOUR, timedelta(minutes=90), 0.5, 2)
SERVICES = (STANDARD, EXPRESS)  # by the truth of "express"


class Order(
    namedtuple("Order", "id time customer place service lines plan", defaults=(None,))
):
    """An order, with the units of each product in `lines`.

    The plan holds the time in microseconds and the route, or None as long as they aren't computed.
    It follows from the other fields, so two orders are equal without it.
    """

    held: dict[str, int]  # units reserved, set when the order starts to wait

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Order) and self[:-1] == other[:-1]

    __hash__ = None


StockChange = namedtuple("StockChange", "time kind warehouse sku quantity")


class Shipment(namedtuple("Shipment", "order warehouse duration")):
    """A shipment, with the time from the order to its arrival in microseconds."""

    __slots__ = ()

    @property
    def arrival(self) -> datetime:
        return self.order.time + timedelta(microseconds=self.duration)

    @property
    def delay(self) -> timedelta:
        """Return how late the order arrives, which is negative if it arrives early."""
        return timedelta(microseconds=self.duration - self.order.service.promise)


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: Counter[str] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.busy_until = -inf
        self.units_moved = dict.fromkeys(MOVEMENT_KINDS, 0)
        self.stock: Counter[str] = Counter() if stock is None else stock
        self.reserved: Counter[str] = Counter()
        self.waiting: dict[str, Order] = {}
        # The same orders for each product of which they miss units, the oldest first
        self.waiting_for: dict[str, dict[str, Order]] = {}

    def count_fillable(self, order: Order) -> int:
        stock, reserved, left = self.stock, self.reserved, order.service.units_left
        return sum(
            min(n, max(0, stock.get(sku, 0) - reserved.get(sku, 0) - left))
            for sku, n in order.lines.items()
        )


def to_microseconds(time: datetime) -> int:
    return (time - EPOCH) // MICROSECOND


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    (latitude1, longitude1), (latitude2, longitude2) = start, end
    phi1, phi2 = radians(latitude1), radians(latitude2)
    lambda1, lambda2 = radians(longitude1), radians(longitude2)
    half_phi, half_lambda = (phi2 - phi1) / 2, (lambda2 - lambda1) / 2
    a = sin(half_phi) ** 2 + cos(phi1) * cos(phi2) * sin(half_lambda) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def find_route(place: Place, warehouse_places: list[Place]) -> Route:
    """Return the distances from all warehouses, the nearest first."""
    distances = [distance_km(start, place) for start in warehouse_places]
    ranking = sorted(range(len(distances)), key=distances.__getitem__)
    return tuple([distances[position] for position in ranking]), tuple(ranking)


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.warehouse_list = list(warehouses.values())
        self.order_ids: set[str] = set()
        # Plain tuples with the fields of StockChange, because they are made faster
        self.movements: list[tuple[datetime, str, str, str, int]] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[datetime, str, str]] = []

    def handle(self, event: Event) -> None:
        time = event.time
        if self.expirations and self.expirations[0][0] <= time:
            self.expire_reservations(time)
        if type(event) is StockChange:
            self.change_stock(event)
        elif event.id not in self.order_ids:
            self.order_ids.add(event.id)
            if event.plan is None:
                route = find_route(event.place, [w.place for w in self.warehouse_list])
                event = event._replace(plan=(to_microseconds(time), route))
            if not self.ship_from_best(event, time, event.plan[0]):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: datetime, now_us: int) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        _, _, _, _, (_, _, km_per_backlog_minute, units_left), lines, (_, route) = order
        needs = lines.items()
        warehouses = self.warehouse_list
        best, best_cost, best_distance = None, inf, inf
        for distance, position in zip(*route):
            # The others are farther, and a backlog only adds to the cost.
            if distance > best_cost + ROUNDING_MARGIN:
                break
            warehouse = warehouses[position]
            cost = distance
            if warehouse.busy_until > now_us:
                cost += (warehouse.busy_until - now_us) / MINUTE * km_per_backlog_minute
            # round() is slow, so it is called only if it can change the result.
            if cost >= best_cost - ROUNDING_MARGIN:
                rounded, best_rounded = round(cost, 3), round(best_cost, 3)
                if rounded > best_rounded or (rounded == best_rounded and warehouse.id > best.id):
                    continue
            stock, reserved = warehouse.stock, warehouse.reserved
            for sku, quantity in needs:
                if stock.get(sku, 0) - reserved.get(sku, 0) - units_left < quantity:
                    break
            else:
                best, best_cost, best_distance = warehouse, cost, distance
        if best is None:
            return False
        self.ship(order, best, best_distance, now, now_us)
        return True

    def ship(
        self, order: Order, warehouse: Warehouse, distance: float, now: datetime, now_us: int
    ) -> None:
        lines = order.lines
        warehouse_id, stock, movements = warehouse.id, warehouse.stock, self.movements
        units = 0
        for sku, quantity in lines.items():
            stock[sku] -= quantity
            movements.append((now, "shipment", warehouse_id, sku, -quantity))
            units += quantity
        warehouse.units_moved["shipment"] -= units
        ready = warehouse.busy_until
        if ready < now_us:
            ready = now_us
        ready += warehouse.seconds_per_line * len(lines) * SECOND
        warehouse.busy_until = ready
        duration = ready + round(distance / TRUCK_KM_PER_HOUR * 60) * MINUTE - order.plan[0]
        # The same as Shipment(...), but without a call of Python code
        self.shipments.append(tuple.__new__(Shipment, (order, warehouse_id, duration)))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, service = order.time, order.service
        now_us, route = order.plan

        def rank(candidate: tuple[float, int]) -> tuple[int, float, str]:
            distance, position = candidate
            warehouse = self.warehouse_list[position]
            backlog = max(warehouse.busy_until - now_us, 0) / MINUTE
            cost = round(distance + backlog * service.km_per_backlog_minute, 3)
            return -warehouse.count_fillable(order), cost, warehouse.id

        _, position = min(zip(*route), key=rank)
        warehouse = self.warehouse_list[position]
        order.held = {}
        warehouse.waiting[order.id] = order
        for sku in order.lines:
            warehouse.waiting_for.setdefault(sku, {})[order.id] = order
        heappush(self.expirations, (now + service.patience, order.id, warehouse.id))
        for sku in order.lines:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: datetime) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        orders = warehouse.waiting_for.get(sku)
        if not orders:
            return
        reserved = warehouse.reserved
        unreserved = warehouse.stock.get(sku, 0) - reserved.get(sku, 0)
        for order in list(orders.values()):
            if unreserved <= 0:
                break
            held, needed = order.held, order.lines[sku]
            quantity = min(needed - held.get(sku, 0), unreserved - order.service.units_left)
            if quantity > 0:
                unreserved -= quantity
                held[sku] = held.get(sku, 0) + quantity
                reserved[sku] += quantity
                if held[sku] == needed:
                    del orders[order.id]
                    if held == order.lines:
                        del warehouse.waiting[order.id]
                        # The units leave the stock and the reservation: `unreserved` stays.
                        self.release(warehouse, order)
                        position = self.warehouse_list.index(warehouse)
                        distances, ranking = order.plan[1]
                        distance = distances[ranking.index(position)]
                        self.ship(order, warehouse, distance, now, to_microseconds(now))

    def release(self, warehouse: Warehouse, order: Order) -> None:
        for sku, quantity in order.held.items():
            warehouse.reserved[sku] -= quantity

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            order = warehouse.waiting.pop(order_id, None)
            if order is not None:
                for sku in order.lines:
                    warehouse.waiting_for[sku].pop(order_id, None)
                self.release(warehouse, order)
                if not self.ship_from_best(order, expiration, to_microseconds(expiration)):
                    self.canceled.append(order)
                for sku in order.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        time, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        stock = warehouse.stock
        in_stock = stock.get(sku, 0)
        if quantity < 0:
            quantity = max(quantity, warehouse.reserved.get(sku, 0) - in_stock)
        stock[sku] = in_stock + quantity
        warehouse.units_moved[kind] += quantity
        self.movements.append((time, kind, warehouse_id, sku, quantity))
        self.serve_waiting(warehouse, sku, time)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    zone = time.tzinfo
    if zone is UTC:
        return time
    return time.replace(tzinfo=UTC) if zone is None else time.astimezone(UTC)


def read_lines(path: str, start: int, end: int) -> list[str]:
    """Return the lines that begin in this part of the file, which ends may be anywhere."""
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            start += len(file.readline()) - 1
        data = file.read(end - start) if start < end else b""
        if data and not data.endswith(b"\n"):
            data += file.readline()
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    lines = data.decode("utf-8").split("\n")
    if not lines[-1]:
        lines.pop()  # what follows the last line break isn't a line
    return lines


def intern_text(value: object) -> object:
    """Return the only object for this text, also after `marshal`. Lookups of it are faster."""
    return sys.intern(value) if type(value) is str else value


def parse_part(
    path: str,
    start: int,
    end: int,
    warehouse_places: dict[str, Place],
    routes: dict[Place, Route | None],
) -> tuple:
    """Parse a part of the events into what `marshal` can send: see `build_events`.

    The `routes` that were found already are used again, and new ones are added.
    """
    scan = json.JSONDecoder().scan_once  # what json.loads calls after some checks
    places = list(warehouse_places.values())
    skus: dict[str, str] = {}
    orders, order_times, changes, change_times = [], [], [], []
    order_positions, change_positions = [], []
    malformed = 0
    for number, line in enumerate(read_lines(path, start, end)):
        try:
            try:
                record, length = scan(line, 0)
            except StopIteration:
                length = -1
            if length != len(line):
                record = json.loads(line)  # accepts spaces around it, and nothing else
            kind = record["type"]
            if kind == "order":
                lines: dict[str, int] = {}
                for item in record["lines"]:
                    sku = item["sku"]
                    sku = skus.get(sku) or skus.setdefault(sku, intern_text(sku))
                    lines[sku] = lines.get(sku, 0) + int(item["quantity"])
                order_id = record["id"]
                if not order_id or not lines or min(lines.values()) <= 0:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                time = parse_time(record["time"])
                place = (float(record["latitude"]), float(record["longitude"]))
                express = bool(record.get("express"))
                if place not in routes:
                    try:
                        routes[place] = find_route(place, places)
                    except ValueError:  # infinite: this matters only if the order is handled
                        routes[place] = None
                customer = intern_text(record.get("customer") or "(unknown)")
                route = routes[place]
                plan = route and (to_microseconds(time), route)
                orders.append((order_id, customer, place, express, lines, plan))
                order_times.append(time)
                order_positions.append(number)
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouse_places or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                time = parse_time(record["time"])
                sku = record["sku"]
                changes.append((kind, warehouse, skus.setdefault(sku, intern_text(sku)), quantity))
                change_times.append(time)
                change_positions.append(number)
        except (KeyError, TypeError, ValueError):
            malformed += 1
    times, positions = order_times + change_times, order_positions + change_positions
    by_time = sorted(range(len(times)), key=positions.__getitem__)
    by_time.sort(key=times.__getitem__)
    return (
        list(zip(*orders)),
        list(zip(*changes)),
        list(map(datetime.isoformat, times)),
        by_time,
        malformed,
    )


def build_events(part: tuple) -> list[Event]:
    """Make the events from the columns of `parse_part`, in the order of their time.

    The loops run in C: `tuple.__new__` makes a named tuple without calling Python code.
    """
    order_columns, change_columns, iso_times, by_time, _ = part
    times = list(map(datetime.fromisoformat, iso_times))
    events: list[Event] = []
    if order_columns:
        ids, customers, places, express, lines, plans = order_columns
        services = map(SERVICES.__getitem__, express)
        rows = zip(ids, times, customers, places, services, lines, plans)
        events = list(map(tuple.__new__, repeat(Order), rows))
    if change_columns:
        rows = zip(times[len(events) :], *change_columns)
        events += map(tuple.__new__, repeat(StockChange), rows)
    return list(map(events.__getitem__, by_time))


def start_parser(
    path: str, jobs: list[tuple[int, int, int]], number: int, places: dict[str, Place]
) -> int:
    """Parse every PARSERS-th part of the file in a copy of this process, and return its id.

    Each job consists of the start and the end of a part, and of the pipe for the result.
    """
    process = os.fork()
    if process:
        return process
    status = 1
    try:
        for position, (_, _, writer) in enumerate(jobs):
            if position % PARSERS != number:
                os.close(writer)  # a pipe ends only when no process has it open
        routes: dict[Place, Route | None] = {}
        for start, end, writer in jobs[number::PARSERS]:
            with open(writer, "wb", buffering=0) as pipe:
                data = memoryview(marshal.dumps(parse_part(path, start, end, places, routes)))
                while data:
                    data = data[pipe.write(data) :]
        status = 0
    finally:
        os._exit(status)  # without the cleanup, which belongs to the first process


def read_parts(path: str, warehouses: dict[str, Warehouse]) -> Iterator[tuple[list[Event], int]]:
    """Return an iterator over the events of each part by time, and its number of malformed lines.

    The other processes start at once, before the first part is asked for.
    """
    places = {warehouse_id: warehouse.place for warehouse_id, warehouse in warehouses.items()}
    size = os.path.getsize(path)
    if size <= PART_BYTES:
        part = parse_part(path, 0, size, places, {})
        return iter([(build_events(part), part[-1])])
    jobs, readers = [], []
    for start in range(0, size, PART_BYTES):
        reader, writer = os.pipe()
        with suppress(OSError):  # a smaller pipe works too
            fcntl(writer, F_SETPIPE_SZ, PIPE_BYTES)
        readers.append(reader)
        jobs.append((start, min(start + PART_BYTES, size), writer))
    processes = [start_parser(path, jobs, number, places) for number in range(PARSERS)]
    for _, _, writer in jobs:
        os.close(writer)
    return receive_parts(readers, processes)


def receive_parts(readers: list[int], processes: list[int]) -> Iterator[tuple[list[Event], int]]:
    try:
        for reader in readers:
            with open(reader, "rb", buffering=0) as pipe:
                part = marshal.loads(pipe.readall())
            yield build_events(part), part[-1]
    finally:  # also if the caller needs no more parts
        for process in processes:
            os.kill(process, SIGKILL)  # all that is needed has been read
            os.waitpid(process, 0)


def read_events(path: str, warehouses: dict[str, Warehouse]) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines."""
    events: list[Event] = []
    malformed = 0
    for part, malformed_in_part in read_parts(path, warehouses):
        events += part
        malformed += malformed_in_part
    events.sort(key=attrgetter("time"))  # fast, because each part is sorted already
    return events, malformed


def read_warehouses(
    folder: str, before_stock: Callable[[dict[str, Warehouse]], None] | None = None
) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day.

    `before_stock` is called with the warehouses when only their stock is still missing.
    """
    warehouses: dict[str, Warehouse] = {}
    with open(os.path.join(folder, "warehouses.csv"), encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            place = float(row["latitude"]), float(row["longitude"])
            warehouses[row["id"]] = Warehouse(row["id"], place, int(row["seconds_per_line"]))
    if before_stock is not None:
        before_stock(warehouses)
    with open(os.path.join(folder, "stock.csv"), encoding="utf-8-sig", newline="") as file:
        rows = csv.reader(file)
        column = {name: index for index, name in enumerate(next(rows, []))}
        for row in rows:
            if row:
                row += [""] * (len(column) - len(row))  # the last fields may be missing
                quantity = row[column["quantity"]]
                warehouse = warehouses.get(row[column["warehouse"]])
                if warehouse is not None and quantity.isdecimal():
                    sku, stock = sys.intern(row[column["sku"]]), warehouse.stock
                    stock[sku] = stock.get(sku, 0) + int(quantity)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:

    def late_by(shipment: Shipment) -> int:
        return shipment.duration - shipment.order.service.promise

    shortest = min(service.promise for service in SERVICES)
    late = [s for s in simulation.shipments if s[2] > shortest and late_by(s) > 0]
    late.sort(key=lambda shipment: (-late_by(shipment), shipment.order.id))
    waiting = sum(len(warehouse.waiting) for warehouse in simulation.warehouses.values())
    lines = [
        f"Orders: {len(simulation.shipments)} shipped, {len(late)} of them late, "
        f"{len(simulation.canceled)} canceled, {waiting} still waiting",
        "Late orders",
    ]
    for shipment in late[:ROWS_SHOWN]:
        order, minutes = shipment.order, late_by(shipment) // MINUTE
        lines.append(f"  {order.id} | {order.customer} | {shipment.warehouse} | {minutes} min late")
    return lines


def median_minutes(times: list[int]) -> float:
    """Return the median of times in microseconds, in minutes."""
    times.sort()
    middle = len(times) // 2
    if len(times) % 2:
        return times[middle] / MINUTE
    return (times[middle - 1] / MINUTE + times[middle] / MINUTE) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    times: dict[str, list[int]] = {name: [] for name in simulation.warehouses}
    for _, warehouse_id, duration in simulation.shipments:
        times[warehouse_id].append(duration)
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{kind} {units:+}" for kind, units in warehouse.units_moved.items())
        taken = times[warehouse_id]
        typical = f"{median_minutes(taken):.0f} min" if taken else "-"
        lines.append(f"  {warehouse_id}: {len(taken)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[tuple[datetime, str, str, str, int]]) -> list[str]:
    # The movements are in the order of their time, so those of an hour are side by side.
    units: dict[datetime, int] = {}
    start = 0
    while start < len(movements):
        hour = movements[start][0].replace(minute=0, second=0, microsecond=0)
        last_moment = hour.replace(minute=59, second=59, microsecond=999_999)
        end = bisect_right(movements, last_moment, start, key=itemgetter(0))
        units[hour] = sum([abs(movement[4]) for movement in movements[start:end]])
        start = end
    busiest = sorted(units.items(), key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {n} units" for hour, n in busiest)]


def replay_while_reading(
    parts: Iterator[tuple[list[Event], int]], simulation: Simulation
) -> tuple[int, int] | None:
    """Handle the events while the rest of the file is still being parsed.

    The file is roughly in the order of time. So we guess that no later part has an event from
    before the part that was read last, and handle what is older than that. Return the numbers of
    events and malformed lines, or None if the guess was wrong and the simulation is useless.
    """
    handle, get_time = simulation.handle, attrgetter("time")
    count = malformed = 0
    waiting: list[Event] = []  # in the order of their time
    handled_until = None
    for part, malformed_in_part in parts:
        malformed += malformed_in_part
        count += len(part)
        if part:
            newest = part[0].time
            if handled_until is not None and newest < handled_until:
                return None
            waiting += part
            waiting.sort(key=get_time)  # stable: at the same time, the position in the file counts
            end = bisect_left(waiting, newest, key=get_time)
            if end:
                handled_until = waiting[end - 1].time
                for event in waiting[:end]:
                    handle(event)
                del waiting[:end]
    for event in waiting:
        handle(event)
    return count, malformed


def main() -> None:
    gc.disable()  # nearly everything lives until the end, so there is nothing to collect
    folder = sys.argv[1]
    path = os.path.join(folder, "events.jsonl")
    parts: Iterator[tuple[list[Event], int]] = iter(())

    def start_reading(warehouses: dict[str, Warehouse]) -> None:
        nonlocal parts
        parts = read_parts(path, warehouses)

    simulation = Simulation(read_warehouses(folder, before_stock=start_reading))
    counts = replay_while_reading(parts, simulation)
    if counts is None:  # start again, with all events in their order
        simulation = Simulation(read_warehouses(folder))
        events, malformed = read_events(path, simulation.warehouses)
        for event in events:
            simulation.handle(event)
        counts = len(events), malformed
    report = [f"Events: {counts[0]}, and {counts[1]} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # skips freeing several hundred thousand objects one by one


if __name__ == "__main__":
    main()

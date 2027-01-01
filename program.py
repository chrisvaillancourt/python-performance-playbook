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
from collections import Counter, defaultdict, namedtuple
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from io import StringIO
from itertools import accumulate, chain, pairwise
from math import asin, cos, inf, radians, sin, sqrt
from operator import attrgetter, itemgetter
from sys import intern

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
MINUTE = timedelta(minutes=1)
# The replay counts the time in microseconds since 1970, as datetimes are slow to calculate with.
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)
MICROSECONDS_PER_SECOND = 1_000_000
MICROSECONDS_PER_MINUTE = 60_000_000
LONG_AGO = -(10**18)  # before the year 1
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
# The part of the file for each process. This one comes first, and then takes the results of the
# others one after the other, so that the later ones have time for more.
SHARES = (0.25, 0.22, 0.25, 0.28)
MIN_BYTES_FOR_PROCESSES = 400_000  # starting them isn't worth it for less
BLOCK_SIZE = 200_000  # bytes
ROUNDING_SLACK_KM = 0.002  # costs that differ by more also differ when rounded to 3 decimals

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange
type Ranking = tuple[tuple[float, ...], tuple[int, ...]]  # see rank_warehouses

# The rules for one kind of shipping:
#   promise: microseconds from the order to its arrival
#   patience: how long an order waits for missing units, as a timedelta
#   km_per_backlog_minute: how much farther we drive to avoid a minute of backlog
#   units_left: units of each product that such an order must leave in the warehouse
Service = namedtuple("Service", "promise patience km_per_backlog_minute units_left")
EXPRESS = Service(8 * 60 * MICROSECONDS_PER_MINUTE, timedelta(minutes=30), 2.0, 0)
STANDARD = Service(24 * 60 * MICROSECONDS_PER_MINUTE, timedelta(minutes=90), 0.5, 2)

StockChange = namedtuple("StockChange", "time kind warehouse sku quantity")


class Order:
    __slots__ = ("customer", "held", "id", "lines", "place", "ranking", "service", "ticks", "time")

    def __init__(
        self,
        id: str,
        time: datetime,
        customer: str,
        place: Place,
        service: Service,
        lines: dict[str, int],
        ticks: int | None = None,
        ranking: Ranking | None = None,
    ) -> None:
        self.id = id
        self.time = time
        self.customer = customer
        self.place = place
        self.service = service
        self.lines = lines
        # Two values derived from time and place, which the simulation adds if they are missing
        self.ticks = ticks  # microseconds since 1970
        self.ranking = ranking
        self.held: dict[str, int] | None = None  # units reserved, once the order has to wait

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Order):
            return NotImplemented
        fields = attrgetter("id", "time", "customer", "place", "service", "lines", "held")
        return fields(self) == fields(other)


class Shipment:
    __slots__ = ("duration", "order", "warehouse")

    def __init__(self, order: Order, warehouse: str, duration: int) -> None:
        self.order = order
        self.warehouse = warehouse
        self.duration = duration  # microseconds from the order to its arrival

    @property
    def arrival(self) -> datetime:
        return self.order.time + timedelta(microseconds=self.duration)

    @property
    def delay(self) -> timedelta:
        """Return how late the order arrives, which is negative if it arrives early."""
        promise = timedelta(microseconds=self.order.service.promise)
        return self.arrival - self.order.time - promise


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: Counter[str] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.busy_until = LONG_AGO  # in microseconds since 1970
        self.position = 0  # in the list of the simulation
        self.stock = Counter() if stock is None else stock
        self.reserved: Counter[str] = Counter()
        self.waiting: dict[str, Order] = {}
        # The same orders for each product, so that a delivery finds them without a search
        self.waiting_for: dict[str, dict[str, Order]] = {}

    def start_waiting(self, order: Order) -> None:
        order.held = {}
        self.waiting[order.id] = order
        for sku in order.lines:
            self.waiting_for.setdefault(sku, {})[order.id] = order

    def stop_waiting(self, order: Order) -> None:
        del self.waiting[order.id]
        for sku in order.lines:
            del self.waiting_for[sku][order.id]


def count_ticks(time: datetime) -> int:
    """Return the microseconds since 1970."""
    return (time - EPOCH) // MICROSECOND


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1, lambda1, phi2, lambda2 = map(radians, (*start, *end))
    sin_phi, sin_lambda = sin((phi2 - phi1) / 2), sin((lambda2 - lambda1) / 2)
    a = sin_phi * sin_phi + cos(phi1) * cos(phi2) * (sin_lambda * sin_lambda)
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def make_ranker(starts: list[Place]) -> Callable[[float, float], Ranking]:
    """Return a function that ranks the warehouses at the given places for a customer.

    It returns the distances in the order of the list, and the positions in the list, the nearest
    warehouse first.
    """
    # The formula is that of distance_km. What depends only on the warehouse is computed once.
    origins = [(radians(phi), radians(lam), cos(radians(phi))) for phi, lam in starts]
    diameter = 2 * EARTH_RADIUS_KM
    everyone = range(len(starts))
    known_positions: dict[tuple[int, ...], tuple[int, ...]] = {}

    def rank_warehouses(latitude: float, longitude: float) -> Ranking:
        phi2, lambda2 = radians(latitude), radians(longitude)
        cos_phi2 = cos(phi2)
        distances = []
        for phi1, lambda1, cos_phi1 in origins:
            sin_phi, sin_lambda = sin((phi2 - phi1) / 2), sin((lambda2 - lambda1) / 2)
            a = sin_phi * sin_phi + cos_phi1 * cos_phi2 * (sin_lambda * sin_lambda)
            distances.append(diameter * asin(sqrt(a)))
        positions = tuple(sorted(everyone, key=distances.__getitem__))
        # There are few different orders. marshal writes a shared object only once.
        positions = known_positions.setdefault(positions, positions)
        return tuple(distances), positions

    return rank_warehouses


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.warehouse_list = list(warehouses.values())  # Ranking refers to these positions
        # For each product the units in stock that aren't reserved, in the order of warehouse_list.
        # Having the warehouses side by side saves most of the lookups in their Counters.
        self.free = defaultdict(lambda: [0] * len(self.warehouse_list))
        for position, warehouse in enumerate(self.warehouse_list):
            warehouse.position = position
            for sku, units in warehouse.stock.items():
                self.free[sku][position] = units
        self.rank_warehouses = make_ranker([w.place for w in self.warehouse_list])
        self.order_ids: set[str] = set()
        # Plain tuples with the fields of StockChange, which take a fraction of the time to make
        self.movements: list[tuple[datetime, str, str, str, int]] = []
        self.shipments: list[Shipment] = []
        self.late: list[Shipment] = []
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
            if event.ticks is None:
                event.ticks = count_ticks(event.time)
            if not self.ship_from_best(event, event.time, event.ticks):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: datetime, now_ticks: int) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had.

        The nearest warehouses come first. As the cost is never below the distance, the search
        ends where the distance alone exceeds the best cost.
        """
        service, free, warehouses = order.service, self.free, self.warehouse_list
        km_per_backlog_minute, units_left = service.km_per_backlog_minute, service.units_left
        needs = [(free[sku], n + units_left) for sku, n in order.lines.items()]
        best = None
        best_cost = limit = inf
        distances, positions = order.ranking
        for position in positions:
            distance = distances[position]
            if distance > limit:
                break
            for units, needed in needs:
                if units[position] < needed:
                    break
            else:
                warehouse = warehouses[position]
                cost = distance
                busy_until = warehouse.busy_until
                if busy_until > now_ticks:
                    backlog = (busy_until - now_ticks) / MICROSECONDS_PER_MINUTE
                    cost += backlog * km_per_backlog_minute
                # Rounding is slow, and it only matters if the costs are almost the same.
                if cost < best_cost - ROUNDING_SLACK_KM or (
                    cost <= limit
                    and (round(cost, 3), warehouse.id) < (round(best_cost, 3), best.id)
                ):
                    best, best_cost, best_distance = warehouse, cost, distance
                    limit = cost + ROUNDING_SLACK_KM
        if best is None:
            return False
        self.ship(order, best, best_distance, now, now_ticks)
        return True

    def ship(
        self, order: Order, warehouse: Warehouse, distance: float, now: datetime, now_ticks: int
    ) -> None:
        stock, warehouse_id, lines = warehouse.stock, warehouse.id, order.lines
        free, position = self.free, warehouse.position
        for sku, quantity in lines.items():
            stock[sku] -= quantity
            free[sku][position] -= quantity
            self.movements.append((now, "shipment", warehouse_id, sku, -quantity))
        start = warehouse.busy_until
        if start < now_ticks:
            start = now_ticks
        ready = start + warehouse.seconds_per_line * len(lines) * MICROSECONDS_PER_SECOND
        warehouse.busy_until = ready
        travel = round(distance / TRUCK_KM_PER_HOUR * 60) * MICROSECONDS_PER_MINUTE
        duration = ready + travel - order.ticks
        shipment = Shipment(order, warehouse_id, duration)
        self.shipments.append(shipment)
        if duration > order.service.promise:
            self.late.append(shipment)

    def release(self, order: Order, warehouse: Warehouse) -> None:
        """End the waiting of the order, and free the units that it holds."""
        warehouse.stop_waiting(order)
        warehouse.reserved.subtract(order.held)
        for sku, quantity in order.held.items():
            self.free[sku][warehouse.position] += quantity

    def count_fillable(self, order: Order, position: int) -> int:
        """Return how many units of the order the warehouse at this position can give."""
        fillable = 0
        for sku, quantity in order.lines.items():
            available = self.free[sku][position] - order.service.units_left
            if available > 0:
                fillable += min(quantity, available)
        return fillable

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, km_per_backlog_minute = order.time, order.service.km_per_backlog_minute
        choices = []
        for warehouse, distance in zip(self.warehouse_list, order.ranking[0]):
            backlog = max(warehouse.busy_until - order.ticks, 0) / MICROSECONDS_PER_MINUTE
            cost = round(distance + backlog * km_per_backlog_minute, 3)
            choices.append((-self.count_fillable(order, warehouse.position), cost, warehouse.id))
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
        units, position = self.free[sku], warehouse.position
        for order in list(orders.values()):
            held = order.held
            missing = order.lines[sku] - held.get(sku, 0)
            quantity = min(missing, units[position] - order.service.units_left)
            if quantity > 0:
                held[sku] = held.get(sku, 0) + quantity
                warehouse.reserved[sku] += quantity
                units[position] -= quantity
                if held == order.lines:
                    self.release(order, warehouse)
                    distance = distance_km(warehouse.place, order.place)
                    self.ship(order, warehouse, distance, now, count_ticks(now))

    def expire_reservations(self, now: datetime) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            order = warehouse.waiting.get(order_id)
            if order is not None:
                self.release(order, warehouse)
                if not self.ship_from_best(order, expiration, count_ticks(expiration)):
                    self.canceled.append(order)
                for sku in order.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        time, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        units, position = self.free[sku], warehouse.position
        quantity = max(quantity, -units[position])
        units[position] += quantity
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
    lines: Iterable[str], warehouses: dict[str, Warehouse]
) -> tuple[list[datetime], list[tuple], int]:
    """Return the times of the events in ascending order, their other fields, and the number of
    malformed lines. The fields are those that make_events expects."""
    scan = make_scanner(JsonOptions)
    rank_warehouses = make_ranker([warehouse.place for warehouse in warehouses.values()])
    rankings: dict[Place, Ranking] = {}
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
                    if type(sku) is str:
                        # One object for each product, also after marshal, makes lookups faster.
                        sku = intern(sku)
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
                fields = record["id"], customer, place, is_express, units, count_ticks(time), ranking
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
            order_id, customer, place, is_express, lines, ticks, ranking = fields
            service = EXPRESS if is_express else STANDARD
            order = Order(order_id, time, customer, place, service, lines, ticks, ranking)
            events.append(order)
    return events


def read_lines(path: str, start: int, end: int) -> Iterator[str]:
    """Return the lines that begin at the positions from start to end (exclusive) of the file."""
    return chain.from_iterable(read_blocks(path, start, end))


def read_blocks(path: str, start: int, end: int) -> Iterator[list[str]]:
    # Small blocks use the same memory again and again, which is faster than getting more.
    with open(path, "rb") as file:
        if start:
            file.seek(start - 1)
            # This line belongs to the part before, unless it is only the line break.
            start += len(file.readline()) - 1
        while start < end:
            data = file.read(min(BLOCK_SIZE, end - start))
            if data[-1:] != b"\n":
                data += file.readline()
            start += len(data)
            if b"\r" in data:
                data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            lines = data.decode("utf-8").split("\n")
            if not lines[-1]:
                del lines[-1]  # there is no line after the last line break
            yield lines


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
    shares = SHARES if size >= MIN_BYTES_FOR_PROCESSES else (1,)
    bounds = [0, *(int(size * share) for share in accumulate(shares))]
    bounds[-1] = size
    parsers = [start_parser(path, *part, warehouses) for part in pairwise(bounds[1:])]
    times, rows, malformed = parse_lines(read_lines(path, 0, bounds[1]), warehouses)
    events = make_events(times, rows)
    for _, pipe in parsers:
        with pipe:
            result = pipe.read()
        texts, rows, more_malformed = marshal.loads(result)
        events += make_events(map(datetime.fromisoformat, texts), rows)
        malformed += more_malformed
    if any([os.waitpid(pid, 0)[1] for pid, _ in parsers]):
        raise RuntimeError("a process that parses events has failed")
    events.sort(key=attrgetter("time"))  # fast, as each part is sorted already
    return events, malformed


def read_csv(path: str, columns: list[str]) -> list[tuple[str | None, ...]]:
    """Return the given columns of each row, with None where the row is too short."""
    with open(path, "rb") as file:
        text = file.read().decode("utf-8").removeprefix("\ufeff")
    rows = csv_reader(StringIO(text, newline=""))
    header = next(rows, columns)
    positions = [header.index(column) for column in columns]
    width = max(positions) + 1
    pick = itemgetter(*positions)
    return [
        pick(row if len(row) >= width else row + [None] * (width - len(row)))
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
            sku = intern(sku) if sku else sku
            stock[sku] = stock.get(sku, 0) + int(units)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    late = sorted(simulation.late, key=lambda shipment: (-shipment.delay, shipment.order.id))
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


def describe_warehouses(simulation: Simulation, units: dict[str, dict[str, int]]) -> list[str]:
    minutes: dict[str, list[float]] = {name: [] for name in simulation.warehouses}
    for shipment in simulation.shipments:
        minutes[shipment.warehouse].append(shipment.duration / MICROSECONDS_PER_MINUTE)
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        moved = ", ".join(f"{kind} {units[kind][warehouse_id]:+}" for kind in units)
        taken = minutes[warehouse_id]
        typical = f"{median(taken):.0f} min" if taken else "-"
        lines.append(f"  {warehouse_id}: {len(taken)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def sum_movements(
    simulation: Simulation,
) -> tuple[dict[str, dict[str, int]], dict[datetime, int]]:
    """Return the units of each kind by warehouse, and the units in either direction by hour."""
    units_by_kind = {
        kind: dict.fromkeys(simulation.warehouses, 0) for kind in (*CHANGE_KINDS, "shipment")
    }
    units_by_hour: dict[datetime, int] = {}
    # The movements are in the order of time, so that the hour rarely changes.
    hour = last = datetime.min.replace(tzinfo=UTC)
    units = 0
    for time, kind, warehouse_id, _, quantity in simulation.movements:
        if time > last:
            if units:
                units_by_hour[hour] = units
            hour = time.replace(minute=0, second=0, microsecond=0)
            last = time.replace(minute=59, second=59, microsecond=999_999)
            units_by_hour[hour] = units = 0  # it counts even if all its movements are of 0 units
        units_by_kind[kind][warehouse_id] += quantity
        units += abs(quantity)
    if simulation.movements:
        units_by_hour[hour] = units
    return units_by_kind, units_by_hour


def describe_hours(units: dict[datetime, int]) -> list[str]:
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
    units_by_kind, units_by_hour = sum_movements(simulation)
    report += describe_warehouses(simulation, units_by_kind) + describe_hours(units_by_hour)
    print("\n".join(report))
    sys.stdout.flush()
    os._exit(0)  # without freeing all the objects one by one


if __name__ == "__main__":
    main()

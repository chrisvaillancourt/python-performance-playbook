"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: several processes parse the events and look for the nearest warehouses of each
customer. They send plain tuples, which `marshal` reads quickly. The simulation itself is
sequential. It counts time in whole microseconds since 1970 (UTC), as integers are faster than
`datetime`, and looks at the near warehouses first, as they mostly make the others irrelevant.
"""

import gc
import marshal
import math
import os
import sys
from _json import make_scanner  # the scanner of `json`, without its slow import of `re`
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from fcntl import F_SETPIPE_SZ, fcntl
from heapq import heappop, heappush
from operator import itemgetter

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)
SECOND = 1_000_000  # in microseconds, as all integers that are times or durations
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
CLEARLY_KM = 0.002  # costs that differ by more than this also differ when they are rounded
WORKERS = 3  # besides the process that simulates
BYTES_PER_PART = 300_000
PIPE_BYTES = 1 << 20
DISORDER = 30 * MINUTE  # how late a line is expected to be in the file; only a guess

# These appear only in annotations, which are never evaluated.
TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from typing import BinaryIO

type Place = tuple[float, float]  # latitude and longitude in degrees
type Site = tuple[float, float, float]  # a place in the form that `distances_km` needs
type Ranking = tuple[tuple[float, ...], tuple[int, ...]]  # see `rank_sites`
type Event = Order | StockChange
type Part = tuple[list[tuple], int]  # rows of events, and the number of malformed lines


def to_microseconds(time: datetime) -> int:
    return (time - EPOCH) // MICROSECOND


def to_datetime(microseconds: int) -> datetime:
    return EPOCH + timedelta(microseconds=microseconds)


class Service:
    """The rules for one kind of shipping."""

    def __init__(self, hours: int, patience: int, km_per_minute: float, units_left: int) -> None:
        self.promise = hours * HOUR  # from the order to its arrival
        self.patience = patience * MINUTE  # how long an order waits for missing units
        self.km_per_backlog_minute = km_per_minute  # how much farther we drive to avoid a minute
        self.units_left = units_left  # of each product, that such an order must leave


EXPRESS = Service(8, 30, 2.0, 0)
STANDARD = Service(24, 90, 0.5, 2)
SERVICES = (STANDARD, EXPRESS)  # the position is the value of `express` in an order


# Events and shipments are tuples with names, as `tuple.__new__` makes them from a row without
# running any Python code. The constructors take the values in a more convenient form.
class Order(tuple):
    """time, id, customer, place, express, lines (units by product), ranking or None"""

    __slots__ = ()

    def __new__(
        cls, id: str, time: datetime, customer: str, place: Place, service: Service,
        lines: dict[str, int],
    ) -> Order:  # fmt: skip
        express = service is EXPRESS
        return tuple.__new__(
            cls, (to_microseconds(time), id, customer, place, express, lines, None)
        )

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Order) and self[:6] == other[:6]  # the ranking is only a cache

    __hash__ = None
    time, id, customer = (property(itemgetter(i)) for i in range(3))


class StockChange(tuple):
    """time, kind, warehouse, sku, quantity"""

    __slots__ = ()

    def __new__(
        cls, time: datetime, kind: str, warehouse: str, sku: str, quantity: int
    ) -> StockChange:
        return tuple.__new__(cls, (to_microseconds(time), kind, warehouse, sku, quantity))


class Shipment(tuple):
    """order, warehouse, arrival in microseconds, delay in microseconds (negative if early)"""

    __slots__ = ()
    order, warehouse = (property(itemgetter(i)) for i in range(2))
    arrival = property(lambda self: to_datetime(self[2]))
    delay = property(lambda self: timedelta(microseconds=self[3]))


class Reservation:
    """An order that waits in a warehouse, and the units that it has got and still needs."""

    __slots__ = ("held", "missing", "order")

    def __init__(self, order: Order, lines: dict[str, int]) -> None:
        self.order = order
        self.held: dict[str, int] = {}
        self.missing = dict(lines)


class Warehouse:
    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: dict[str, int] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.busy_until = -(10**18)  # long ago
        self.free = defaultdict(int, stock or {})  # the units that aren't reserved
        self.moved = dict.fromkeys((*CHANGE_KINDS, "shipment"), 0)  # units by kind
        self.durations: list[float] = []  # minutes from the order to its arrival
        self.waiting: dict[str, Reservation] = {}
        # for each product the waiting orders that still need it, the oldest first
        self.queues: defaultdict[str, dict[str, Reservation]] = defaultdict(dict)

    @property
    def reserved(self) -> Counter[str]:
        units: Counter[str] = Counter()
        for reservation in self.waiting.values():
            units.update(reservation.held)
        return units

    @property
    def stock(self) -> Counter[str]:
        units = self.reserved
        units.update(self.free)
        return units


def prepare_place(place: Place) -> Site:
    """Return the latitude and the longitude in radians, and the cosine of the latitude."""
    phi = math.radians(place[0])
    return phi, math.radians(place[1]), math.cos(phi)


def distances_km(sites: list[Site], place: Place) -> list[float]:
    """Return the lengths of the great circles between each of the sites and a place."""
    sin, asin, sqrt = math.sin, math.asin, math.sqrt
    phi2, lambda2, cos2 = prepare_place(place)
    return [
        2 * EARTH_RADIUS_KM * asin(sqrt(
            sin((phi2 - phi1) / 2) ** 2 + cos1 * cos2 * sin((lambda2 - lambda1) / 2) ** 2
        ))
        for phi1, lambda1, cos1 in sites
    ]  # fmt: skip


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    return distances_km([prepare_place(start)], end)[0]


def rank_sites(sites: list[Site], place: Place) -> Ranking:
    """Return the distances in ascending order, and the positions of the sites they belong to."""
    distances = distances_km(sites, place)
    positions = sorted(range(len(sites)), key=distances.__getitem__)
    distances.sort()
    return tuple(distances), tuple(positions)


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.by_position = list(warehouses.values())
        self.sites = [prepare_place(warehouse.place) for warehouse in self.by_position]
        self.handled = 0
        self.order_ids: set[str] = set()
        self.movements: list[StockChange] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[int, str, str]] = []

    def handle_all(self, events: list[Event]) -> None:
        for event in events:
            self.handle(event)
        self.handled += len(events)

    def handle(self, event: Event) -> None:
        now = event[0]
        if self.expirations and self.expirations[0][0] <= now:
            self.expire_reservations(now)
        if type(event) is StockChange:
            self.change_stock(event)
        elif event[1] not in self.order_ids:
            self.order_ids.add(event[1])
            if not self.ship_from_best(event, now):
                self.reserve(event)

    def ship_from_best(self, order: Order, now: int) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        _, _, _, place, express, lines, ranking = order
        service = SERVICES[express]
        units_left = service.units_left
        by_position = self.by_position
        items = lines.items()
        distances, positions = ranking or rank_sites(self.sites, place)
        best = None
        best_cost = limit = math.inf
        i, count = 0, len(distances)  # An index is faster than `zip`, as we rarely get past 2.
        while i < count:
            distance = distances[i]
            if distance > limit:
                break  # This one costs more than the best, and so do all that follow.
            warehouse = by_position[positions[i]]
            i += 1
            free = warehouse.free
            for sku, quantity in items:
                if free[sku] - units_left < quantity:
                    break
            else:
                cost = distance
                backlog = warehouse.busy_until - now
                if backlog > 0:
                    cost += backlog / MINUTE * service.km_per_backlog_minute
                # Rounding is slow, and seldom matters.
                if cost < best_cost - CLEARLY_KM or (
                    cost <= limit
                    and (round(cost, 3), warehouse.id) < (round(best_cost, 3), best.id)
                ):
                    best, best_cost, best_distance = warehouse, cost, distance
                    limit = cost + CLEARLY_KM
        if best is None:
            return False
        self.ship(order, best, best_distance, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, distance: float, now: int) -> None:
        ordered, _, _, _, express, lines, _ = order
        warehouse_id = warehouse.id
        free = warehouse.free
        movements = self.movements
        units = 0
        for sku, quantity in lines.items():
            free[sku] -= quantity
            units += quantity
            movements.append(
                new_tuple(StockChange, (now, "shipment", warehouse_id, sku, -quantity))
            )
        warehouse.moved["shipment"] -= units
        start = warehouse.busy_until
        if start < now:
            start = now
        done = start + warehouse.seconds_per_line * len(lines) * SECOND
        warehouse.busy_until = done
        duration = done + round(distance / TRUCK_KM_PER_HOUR * 60) * MINUTE - ordered
        warehouse.durations.append(duration / MINUTE)
        delay = duration - SERVICES[express].promise
        self.shipments.append(
            new_tuple(Shipment, (order, warehouse_id, ordered + duration, delay))
        )

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, order_id, _, place, express, lines, ranking = order
        service = SERVICES[express]
        distances, positions = ranking or rank_sites(self.sites, place)
        fillable = []
        for position in positions:
            free = self.by_position[position].free
            units = 0
            for sku, quantity in lines.items():
                units += min(quantity, max(0, free[sku] - service.units_left))
            fillable.append(units)
        most = max(fillable)
        choices = []
        for distance, position, units in zip(distances, positions, fillable):
            if units == most:
                warehouse = self.by_position[position]
                backlog = max(warehouse.busy_until - now, 0) / MINUTE
                cost = round(distance + backlog * service.km_per_backlog_minute, 3)
                choices.append((cost, warehouse.id))
        warehouse = self.warehouses[min(choices)[1]]
        reservation = warehouse.waiting[order_id] = Reservation(order, lines)
        heappush(self.expirations, (now + service.patience, order_id, warehouse.id))
        for sku in lines:
            warehouse.queues[sku][order_id] = reservation
        for sku in lines:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: int) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        queue = warehouse.queues.get(sku)
        if not queue:
            return
        free = warehouse.free
        for order_id, reservation in list(queue.items()):
            if free[sku] <= 0:
                break
            order, held, missing = reservation.order, reservation.held, reservation.missing
            quantity = min(missing[sku], free[sku] - SERVICES[order[4]].units_left)
            if quantity > 0:
                held[sku] = held.get(sku, 0) + quantity
                free[sku] -= quantity
                missing[sku] -= quantity
                if not missing[sku]:
                    del missing[sku], queue[order_id]
                    if not missing:
                        del warehouse.waiting[order_id]
                        for name, units in held.items():  # `ship` takes them again.
                            free[name] += units
                        self.ship(order, warehouse, distance_km(warehouse.place, order[3]), now)

    def expire_reservations(self, now: int) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            reservation = warehouse.waiting.pop(order_id, None)
            if reservation is not None:
                for sku in reservation.missing:
                    del warehouse.queues[sku][order_id]
                for sku, quantity in reservation.held.items():
                    warehouse.free[sku] += quantity
                if not self.ship_from_best(reservation.order, expiration):
                    self.canceled.append(reservation.order)
                for sku in reservation.held:
                    self.serve_waiting(warehouse, sku, expiration)

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        now, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        free = warehouse.free
        if quantity < -free[sku]:
            quantity = -free[sku]
            change = new_tuple(StockChange, (now, kind, warehouse_id, sku, quantity))
        free[sku] += quantity
        warehouse.moved[kind] += quantity
        self.movements.append(change)
        self.serve_waiting(warehouse, sku, now)


new_tuple = tuple.__new__
get_time = itemgetter(0)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


class JsonRules:
    """What `make_scanner` wants to know; the same as in `json.loads`."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float, parse_int = float, int
    parse_constant = float  # NaN, Infinity and -Infinity


def parse_events(
    text: str, warehouses: dict[str, Warehouse], customers: dict[Place, tuple[Place, Ranking]]
) -> Part:
    """Return the rows of `Order` and `StockChange`, and the number of malformed lines.

    The result has only built-in types, and equal products and places are the same objects, which
    makes it small and quick to send to another process. `customers` keeps what is known about
    places for the next part.
    """
    scan = make_scanner(JsonRules)
    sites = [prepare_place(warehouse.place) for warehouse in warehouses.values()]
    skus: dict[str, str] = {}
    rows: list[tuple] = []
    malformed = 0
    start, length = 0, len(text)
    while start < length:
        end = text.find("\n", start)
        if end < 0:
            end = length
        try:
            # Only objects are valid. Most broken lines fail here, without a slow error message.
            if text[end - 1] != "}" and not text[start:end].rstrip(" \t").endswith("}"):
                raise ValueError("not an object")
            while text[start] in " \t":
                start += 1
            record, stop = scan(text, start)
            if stop != end and text[stop:end].strip(" \t"):
                raise ValueError("something follows the object")
            kind = record["type"]
            if kind == "order":
                lines: dict[str, int] = {}
                for line in record["lines"]:
                    sku = line["sku"]
                    sku = skus.setdefault(sku, sku)
                    lines[sku] = lines.get(sku, 0) + int(line["quantity"])
                if not record["id"] or not lines or min(lines.values()) <= 0:
                    raise ValueError("an order needs an id, and a positive quantity of something")
                time = to_microseconds(parse_time(record["time"]))
                place = float(record["latitude"]), float(record["longitude"])
                known = customers.get(place)
                if known is None:
                    try:
                        ranking = rank_sites(sites, place)
                    except ValueError:
                        ranking = None  # not a place on earth, which matters only if it is used
                    known = customers[place] = place, ranking
                place, ranking = known
                customer = record.get("customer") or "(unknown)"
                express = bool(record.get("express"))
                rows.append((time, record["id"], customer, place, express, lines, ranking))
            else:
                warehouse, quantity = record["warehouse"], int(record["quantity"])
                is_positive = quantity > 0 or kind == "correction"
                if kind not in CHANGE_KINDS or warehouse not in warehouses or not is_positive:
                    raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
                time = to_microseconds(parse_time(record["time"]))
                sku = record["sku"]
                rows.append((time, kind, warehouse, skus.setdefault(sku, sku), quantity))
        except (KeyError, TypeError, ValueError, StopIteration):
            malformed += 1
        start = end + 1
    return rows, malformed


def read_lines(path: str, start: int, end: int) -> str:
    """Return the lines that begin in a part of the file, with the line ends that `open` makes."""
    with open(path, "rb", buffering=0) as file:
        if start:
            file.seek(start - 1)
            start += len(file.readline()) - 1  # the rest of a line that began before
        file.seek(start)
        data = file.read(max(0, end - start))
        while data and not data.endswith(b"\n"):
            more = file.read(4096)
            if not more:
                break
            data += more[: more.find(b"\n") + 1] or more
    if b"\r" in data:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return data.decode("utf-8")


def start_parsing(path: str, warehouses: dict[str, Warehouse]) -> Iterator[Part]:
    """Start to parse the parts of the file in several processes.

    The iterator that is returned waits for the results and yields them in order.
    """
    size = os.path.getsize(path)
    count = size // BYTES_PER_PART + 1
    bounds = [size * i // count for i in range(count + 1)]
    if count == 1:
        return iter([parse_events(read_lines(path, 0, size), warehouses, {})])
    workers = []
    for first in range(min(WORKERS, count)):
        reader, writer = os.pipe()
        try:
            fcntl(writer, F_SETPIPE_SZ, PIPE_BYTES)
        except OSError:
            pass  # It works with a small pipe, too, but the workers may have to wait.
        process = os.fork()
        if not process:
            status = 1
            try:
                customers = {}
                with open(writer, "wb") as pipe:
                    for i in range(first, count, WORKERS):
                        text = read_lines(path, bounds[i], bounds[i + 1])
                        data = marshal.dumps(parse_events(text, warehouses, customers))
                        pipe.write(len(data).to_bytes(8))
                        pipe.write(data)
                        pipe.flush()
                status = 0
            except BaseException:
                sys.excepthook(*sys.exc_info())
            finally:
                os._exit(status)  # Nothing of the parent may run here.
        os.close(writer)
        workers.append((process, open(reader, "rb")))
    return receive_parts(workers, count)


def receive_parts(workers: list[tuple[int, BinaryIO]], count: int) -> Iterator[Part]:
    for i in range(count):
        pipe = workers[i % WORKERS][1]
        length = int.from_bytes(pipe.read(8))
        if not length:
            raise RuntimeError("a process that parses events has failed")
        yield marshal.loads(pipe.read(length))
    for process, pipe in workers:
        pipe.close()
        os.waitpid(process, 0)


def read_events(
    path: str,
    warehouses: dict[str, Warehouse],
    simulation: Simulation | None = None,
    parts: Iterator[Part] | None = None,
) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines.

    A simulation can handle events while others are still being parsed. That relies on lines that
    are at most `DISORDER` too late in the file. If one is later, the simulation is left behind
    incomplete, which shows in its `handled`. `parts` is given if the parsing has already started.
    """
    events: list[Event] = []  # in order, and already handled
    pending: list[Event] = []
    malformed = 0
    for rows, count in parts or start_parsing(path, warehouses):
        malformed += count
        pending += [new_tuple(Order if len(row) == 7 else StockChange, row) for row in rows]
        if simulation and pending:
            pending.sort(key=get_time)  # keeps the order of the file where times are equal
            if events and pending[0][0] < events[-1][0]:
                simulation = None
                continue
            end = bisect_left(pending, pending[-1][0] - DISORDER, key=get_time)
            simulation.handle_all(pending[:end])
            events += pending[:end]
            del pending[:end]
    if simulation:
        simulation.handle_all(pending)
    events += pending
    events.sort(key=get_time)
    return events, malformed


def read_csv(path: str, *columns: str) -> list[tuple[str | None, ...]]:
    """Return some columns of a CSV file, with None where a row is too short."""
    from _csv import reader  # without the dialects of `csv`; the default is the same

    with open(path, encoding="utf-8-sig", newline="") as file:
        rows = reader(file)
        header = {name: position for position, name in enumerate(next(rows, []))}
        padding = [None] * len(header)
        rows = [row if len(row) >= len(header) else row + padding for row in rows if row]
    return list(map(itemgetter(*[header[name] for name in columns]), rows)) if rows else []


def read_warehouses(
    folder: str, before_stock: Callable[[dict[str, Warehouse]], None] | None = None
) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day.

    `before_stock` is called with the warehouses when their stock is still unknown.
    """
    warehouses: dict[str, Warehouse] = {}
    columns = "id", "latitude", "longitude", "seconds_per_line"
    for warehouse, latitude, longitude, seconds in read_csv(f"{folder}/warehouses.csv", *columns):
        place = float(latitude), float(longitude)
        warehouses[warehouse] = Warehouse(warehouse, place, int(seconds))
    if before_stock:
        before_stock(warehouses)
    for warehouse, sku, quantity in read_csv(
        f"{folder}/stock.csv", "warehouse", "sku", "quantity"
    ):
        if warehouse in warehouses and quantity and quantity.isdecimal():
            warehouses[warehouse].free[sku] += int(quantity)
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    late = [shipment for shipment in simulation.shipments if shipment[3] > 0]
    late.sort(key=lambda shipment: (-shipment[3], shipment.order.id))
    waiting = sum(len(warehouse.waiting) for warehouse in simulation.warehouses.values())
    lines = [
        f"Orders: {len(simulation.shipments)} shipped, {len(late)} of them late, "
        f"{len(simulation.canceled)} canceled, {waiting} still waiting",
        "Late orders",
    ]
    for order, warehouse_id, _, delay in late[:ROWS_SHOWN]:
        minutes = delay // MINUTE
        lines.append(f"  {order.id} | {order.customer} | {warehouse_id} | {minutes} min late")
    return lines


def median(values: list[float]) -> float:
    values = sorted(values)
    middle = len(values) // 2
    return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        durations = warehouse.durations
        moved = ", ".join(f"{kind} {units:+}" for kind, units in warehouse.moved.items())
        typical = f"{median(durations):.0f} min" if durations else "-"
        lines.append(f"  {warehouse_id}: {len(durations)} orders, median {typical}")
        lines.append(f"    {moved}, stock at the end {warehouse.stock.total()}")
    return lines


def describe_hours(movements: list[StockChange]) -> list[str]:
    # The movements are in the order of their time, so that each hour is a slice of them.
    units: dict[int, int] = {}
    quantities = list(map(itemgetter(4), movements))
    start = 0
    while start < len(movements):
        hour = movements[start][0] // HOUR
        end = bisect_left(movements, (hour + 1) * HOUR, start, key=get_time)
        units[hour] = sum(map(abs, quantities[start:end]))
        start = end
    busiest = sorted(units.items(), key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    return [
        "Busiest hours",
        *(f"  {to_datetime(hour * HOUR):%Y-%m-%d %H:%M}: {n} units" for hour, n in busiest),
    ]


def main() -> None:
    gc.disable()  # There are no cycles to collect, but many objects to look through.
    folder = sys.argv[1]
    path = f"{folder}/events.jsonl"
    parts = None

    def start(warehouses: dict[str, Warehouse]) -> None:
        nonlocal parts
        parts = start_parsing(path, warehouses)

    simulation = Simulation(read_warehouses(folder, before_stock=start))
    events, malformed = read_events(path, simulation.warehouses, simulation, parts)
    if simulation.handled < len(events):  # The file was less ordered than expected.
        simulation = Simulation(read_warehouses(folder))
        simulation.handle_all(events)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # Freeing every single object would take time.


if __name__ == "__main__":
    main()

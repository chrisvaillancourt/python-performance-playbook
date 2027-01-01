"""Replay a day of events in several warehouses and decide which of them serves each order.

Usage: python program.py data/ (SPEC.md describes the input, the rules and the output)

How it is made fast: child processes parse blocks of the events while this process already
simulates those that are known. All times are whole microseconds since 1970 inside the program,
as floats, which are faster than integers of this size. The classes accept and return datetimes. Records are tuples, since these can be sent between
processes with marshal. The events from a file stay plain tuples, which equal an Order or a
StockChange with the same fields. Slow imports are avoided.
"""

import gc
import io
import marshal
import mmap
import os
import sys
from _csv import reader as read_csv  # the C parts of csv and json, which import much faster
from _json import make_scanner
from _struct import Struct, pack
from bisect import bisect_left
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime, timedelta
from heapq import heappop, heappush
from itertools import repeat
from math import asin, cos, inf, radians, sin, sqrt
from operator import itemgetter

EARTH_RADIUS_KM = 6371.0
TRUCK_KM_PER_HOUR = 60
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)
SECOND = 1_000_000.0
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
CHANGE_KINDS = ("delivery", "return", "correction")
ROWS_SHOWN = 10
ROUNDING = 1.5 * 2**52  # see Simulation.ship

PARSERS = 3  # child processes; the fourth CPU runs the simulation
OWN_BLOCKS = 2  # that the main process parses before it simulates
BLOCK_SIZE = 200_000  # bytes of events that are parsed and sent at once
PIPE_SIZE = 1 << 20
ASSUMED_LATENESS = 20 * MINUTE  # see EarlyStart

type Place = tuple[float, float]  # latitude and longitude in degrees
type Event = Order | StockChange | tuple  # a plain tuple has the same fields
# The distances of all warehouses, the nearest first, and the positions of these warehouses. The
# distances are packed as 8 bytes each, which are sent faster than single numbers.
type Ranking = tuple[bytes, tuple[int, ...]]

# The kinds of shipping are positions in the tuples with their rules.
STANDARD, EXPRESS = 0, 1
PROMISE = (24 * HOUR, 8 * HOUR)  # from the order to its arrival
PATIENCE = (90 * MINUTE, 30 * MINUTE)  # how long an order waits for missing units
KM_PER_BACKLOG_MINUTE = (0.5, 2.0)  # how much farther we drive to avoid a minute of backlog
UNITS_LEFT = (2, 0)  # units of each product that such an order must leave in the warehouse


def to_microseconds(time: datetime) -> float:
    """Return the time as a float, or as an integer where a float isn't exact (after 2255)."""
    exact = (time - EPOCH) // MICROSECOND
    return number if (number := float(exact)) == exact else exact


class Order(tuple):
    """An order: a tuple of the time in microseconds, and then the other arguments in turn.

    The ranking of the warehouses is added when the order is read from a file.
    """

    __slots__ = ()

    def __new__(
        cls, id: str, time: datetime, customer: str, place: Place, service: int,
        lines: dict[str, int], ranking: Ranking | None = None,
    ) -> "Order":  # fmt: skip
        fields = (to_microseconds(time), id, customer, place, service, lines, ranking)
        return tuple.__new__(cls, fields)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, tuple) and self[:6] == other[:6]

    __hash__ = None
    id = property(itemgetter(1))
    customer = property(itemgetter(2))


class StockChange(tuple):
    """A change of the stock: a tuple of the time in microseconds, and then the other arguments."""

    __slots__ = ()

    def __new__(
        cls, time: datetime, kind: str, warehouse: str, sku: str, quantity: int
    ) -> "StockChange":
        return tuple.__new__(cls, (to_microseconds(time), kind, warehouse, sku, quantity))


class Shipment(tuple):
    """A tuple of the order, the id of the warehouse and the time from order to arrival."""

    __slots__ = ()
    warehouse = property(itemgetter(1))

    @property
    def order(self) -> Order:
        return tuple.__new__(Order, self[0])

    @property
    def arrival(self) -> datetime:
        return EPOCH + (self[0][0] + self[2]) * MICROSECOND

    @property
    def delay(self) -> timedelta:
        """Return how late the order arrives, which is negative if it arrives early."""
        order, _, duration = self
        return (duration - PROMISE[order[4]]) * MICROSECOND


class Units(dict):
    """Units of products, like a Counter, whose import would take longer."""

    __slots__ = ()

    def __missing__(self, sku: str) -> int:
        return 0

    def __pos__(self) -> "Units":
        return Units((sku, quantity) for sku, quantity in self.items() if quantity > 0)

    def total(self) -> int:
        return sum(self.values())


class Reservation:
    """An order that waits, and the units it has got so far."""

    __slots__ = ("held", "missing", "order")

    def __init__(self, order: Order) -> None:
        self.order = order
        self.held: dict[str, int] = {}
        self.missing = dict(order[5])


class Warehouse:
    __slots__ = (
        "busy_until", "free", "id", "microseconds_per_line", "place", "reserved",
        "seconds_per_line", "units_at_start", "waiting", "waiting_for",
    )  # fmt: skip

    def __init__(
        self, id: str, place: Place, seconds_per_line: int, stock: dict[str, int] | None = None
    ) -> None:
        self.id = id
        self.place = place
        self.seconds_per_line = seconds_per_line
        self.microseconds_per_line = seconds_per_line * SECOND
        self.busy_until: float = -inf  # microseconds
        self.free: dict[str, int] = dict(stock or {})  # the units that aren't reserved
        self.reserved = Units()
        self.units_at_start = sum(self.free.values())
        self.waiting: dict[str, Reservation] = {}  # by the id of the order, the oldest first
        # the same reservations for each product that they still miss
        self.waiting_for: dict[str, dict[str, Reservation]] = {}

    @property
    def stock(self) -> Units:
        units = Units(self.free)
        for sku, quantity in self.reserved.items():
            units[sku] += quantity
        return units

    def count_fillable(self, order: Order) -> int:
        units_left = UNITS_LEFT[order[4]]
        free = self.free
        units = 0
        for sku, quantity in order[5].items():
            available = free.get(sku, 0) - units_left
            if available > 0:
                units += available if available < quantity else quantity
        return units

    def add_waiting(self, reservation: Reservation) -> None:
        order_id = reservation.order[1]
        self.waiting[order_id] = reservation
        for sku in reservation.missing:
            self.waiting_for.setdefault(sku, {})[order_id] = reservation

    def release(self, reservation: Reservation) -> None:
        """End a reservation: its units are free again."""
        order_id = reservation.order[1]
        del self.waiting[order_id]
        for sku in reservation.missing:
            self.stop_waiting_for(sku, order_id)
        for sku, quantity in reservation.held.items():
            self.reserved[sku] -= quantity
            self.free[sku] += quantity

    def stop_waiting_for(self, sku: str, order_id: str) -> None:
        waiting = self.waiting_for[sku]
        del waiting[order_id]
        if not waiting:
            del self.waiting_for[sku]


def distance_km(start: Place, end: Place) -> float:
    """Return the length of the great circle between two places."""
    phi1, phi2 = radians(start[0]), radians(end[0])
    sin_phi = sin((phi2 - phi1) / 2)
    sin_lambda = sin((radians(end[1]) - radians(start[1])) / 2)
    # x * x can differ from x**2 in the last bit.
    a = sin_phi**2 + cos(phi1) * cos(phi2) * sin_lambda**2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def rank_warehouses(places: list[Place], customer: Place) -> Ranking:
    distances = [distance_km(place, customer) for place in places]
    positions = sorted(range(len(places)), key=distances.__getitem__)
    return pack(f"{len(places)}d", *sorted(distances)), tuple(positions)


class Simulation:
    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouses = warehouses
        self.places = [warehouse.place for warehouse in warehouses.values()]
        self.unpack_distances = Struct(f"{len(warehouses)}d").unpack
        # the warehouses in the sequence of a ranking, for each that has occurred
        self.sequences: dict[tuple[int, ...], list[Warehouse]] = {}
        self.order_ids: set[str] = set()
        self.movements: list[StockChange] = []
        self.shipments: list[Shipment] = []
        self.canceled: list[Order] = []
        self.expirations: list[tuple[float, str, str]] = []
        self.next_expiration = inf

    def handle(self, event: Event) -> None:
        now = event[0]
        if self.next_expiration <= now:
            self.expire_reservations(now)
        if len(event) == 5:  # the fields of a StockChange
            self.change_stock(event)
        elif (order_id := event[1]) not in self.order_ids:
            self.order_ids.add(order_id)
            if not self.ship_from_best(event, now):
                self.reserve(event)

    def rank(self, order: Order) -> Iterator[tuple[float, Warehouse]]:
        """Return the warehouses with their distance from the customer, the nearest first."""
        distances, positions = order[6] or rank_warehouses(self.places, order[3])
        sequence = self.sequences.get(positions)
        if sequence is None:
            warehouses = list(self.warehouses.values())
            sequence = self.sequences[positions] = [warehouses[p] for p in positions]
        return zip(self.unpack_distances(distances), sequence)

    def ship_from_best(self, order: Order, now: float) -> bool:
        """Ship the order if any warehouse has all of it, and return whether one had."""
        service = order[4]
        lines = order[5].items()
        units_left = UNITS_LEFT[service]
        best = None
        # Costs count when rounded to 3 decimals, but rounding is slow. So it is only done for
        # costs that are nearly equal: neither below `clearly_less` nor above `clearly_more`.
        best_cost = clearly_less = clearly_more = inf
        try:  # the same as rank() without a call, which nearly always works
            distances, positions = order[6]
            ranked = zip(self.unpack_distances(distances), self.sequences[positions])
        except (KeyError, TypeError):
            ranked = self.rank(order)
        for distance, warehouse in ranked:
            if distance > clearly_more:
                break  # as are all that follow
            cost = distance
            busy_until = warehouse.busy_until
            if busy_until > now:
                cost += (busy_until - now) / MINUTE * KM_PER_BACKLOG_MINUTE[service]
                if cost > clearly_more:
                    continue
            free = warehouse.free
            try:
                for sku, quantity in lines:
                    if free[sku] - units_left < quantity:
                        break
                else:
                    if cost < clearly_less or (
                        (round(cost, 3), warehouse.id) < (round(best_cost, 3), best.id)
                    ):
                        best, best_distance, best_cost = warehouse, distance, cost
                        clearly_less, clearly_more = cost - 0.002, cost + 0.002
            except KeyError:
                pass  # The warehouse has never had this product.
        if best is None:
            return False
        self.ship(order, best, best_distance, now)
        return True

    def ship(self, order: Order, warehouse: Warehouse, distance: float, now: float) -> None:
        free, warehouse_id, lines = warehouse.free, warehouse.id, order[5]
        movements = self.movements
        for sku, quantity in lines.items():
            free[sku] -= quantity
            movements.append((now, "shipment", warehouse_id, sku, -quantity))
        start = warehouse.busy_until
        if start < now:
            start = now
        warehouse.busy_until = end = start + warehouse.microseconds_per_line * len(lines)
        # This is round(), but faster: a float as large as ROUNDING has no digits after the point.
        minutes = distance / TRUCK_KM_PER_HOUR * 60 + ROUNDING - ROUNDING
        arrival = end + minutes * MINUTE
        self.shipments.append(Shipment((order, warehouse_id, arrival - order[0])))

    def reserve(self, order: Order) -> None:
        """Let the order wait in the warehouse that has the most of it."""
        now, order_id, service = order[0], order[1], order[4]

        most = -1
        for distance, candidate in self.rank(order):
            units = candidate.count_fillable(order)
            if units >= most:
                backlog = max(candidate.busy_until - now, 0) / MINUTE
                cost = round(distance + backlog * KM_PER_BACKLOG_MINUTE[service], 3)
                preference = cost, candidate.id
                if units > most or preference < best_preference:
                    warehouse, most, best_preference = candidate, units, preference
        warehouse.add_waiting(Reservation(order))
        heappush(self.expirations, (now + PATIENCE[service], order_id, warehouse.id))
        self.next_expiration = self.expirations[0][0]
        for sku in order[5]:
            self.serve_waiting(warehouse, sku, now)

    def serve_waiting(self, warehouse: Warehouse, sku: str, now: float) -> None:
        """Reserve available units of a product for the waiting orders, the oldest first."""
        if sku not in warehouse.waiting_for:
            return
        free = warehouse.free
        for reservation in list(warehouse.waiting_for[sku].values()):
            order, missing = reservation.order, reservation.missing
            quantity = min(missing[sku], free.get(sku, 0) - UNITS_LEFT[order[4]])
            if quantity > 0:
                reservation.held[sku] = reservation.held.get(sku, 0) + quantity
                free[sku] -= quantity
                warehouse.reserved[sku] += quantity
                missing[sku] -= quantity
                if not missing[sku]:
                    del missing[sku]
                    warehouse.stop_waiting_for(sku, order[1])
                    if not missing:
                        warehouse.release(reservation)
                        distance = next(d for d, w in self.rank(order) if w is warehouse)
                        self.ship(order, warehouse, distance, now)

    def expire_reservations(self, now: float) -> None:
        """Give orders that have waited too long a last chance elsewhere, or cancel them."""
        while self.expirations and self.expirations[0][0] <= now:
            expiration, order_id, warehouse_id = heappop(self.expirations)
            warehouse = self.warehouses[warehouse_id]
            reservation = warehouse.waiting.get(order_id)
            if reservation is not None:
                warehouse.release(reservation)
                if not self.ship_from_best(reservation.order, expiration):
                    self.canceled.append(tuple.__new__(Order, reservation.order))
                for sku in reservation.held:
                    self.serve_waiting(warehouse, sku, expiration)
        self.next_expiration = self.expirations[0][0] if self.expirations else inf

    def change_stock(self, change: StockChange) -> None:
        """Book a delivery, return or correction, which can't take units that are reserved."""
        now, kind, warehouse_id, sku, quantity = change
        warehouse = self.warehouses[warehouse_id]
        unreserved = warehouse.free.get(sku, 0)
        if quantity < -unreserved:
            quantity = -unreserved
            change = (now, kind, warehouse_id, sku, quantity)
        warehouse.free[sku] = unreserved + quantity
        self.movements.append(change)
        self.serve_waiting(warehouse, sku, now)


def parse_time(text: str) -> datetime:
    """Return the time in UTC, which is also assumed where the offset is missing."""
    time = datetime.fromisoformat(text)
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time.astimezone(UTC)


def intern_sku(sku: object) -> object:
    """Return the one object for this text, which marshal keeps too.

    Dictionaries find a key faster if it is the same object and not just an equal one.
    """
    return sys.intern(sku) if type(sku) is str else sku


class JsonOptions:
    """The options of json.loads, as the scanner wants them."""

    strict = True
    object_hook = object_pairs_hook = array_hook = None
    parse_float, parse_int = float, int
    parse_constant = float  # of NaN, Infinity and -Infinity


scan_json: Callable[[str, int], tuple[object, int]] = make_scanner(JsonOptions)


class EventParser:
    """Turns lines into the fields of events, as plain tuples that marshal can write."""

    def __init__(self, warehouses: dict[str, Warehouse]) -> None:
        self.warehouse_ids = {warehouse_id: warehouse_id for warehouse_id in warehouses}
        self.places = [warehouse.place for warehouse in warehouses.values()]
        self.rankings: dict[Place, Ranking] = {}
        # Equal values are replaced by the same object, which marshal writes only once per block.
        self.customers: dict[str, str] = {}
        self.sequences: dict[tuple[int, ...], tuple[int, ...]] = {}
        self.skus: dict[str, str] = {}

    def parse_block(self, block: bytes) -> tuple[list[tuple], int]:
        """Return the events in the order of their time, and the number of malformed lines."""
        text = block.decode()
        if "\r" in text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = text.split("\n")
        if not lines[-1]:
            lines.pop()  # what follows the last line break isn't a line
        events: list[tuple] = []
        malformed = 0
        for line in lines:
            try:
                if line[-1:] != "}" or line[0] != "{":
                    line = line.strip(" \t")
                    if line[-1:] != "}":  # can't be an object; the scanner is slow to refuse it
                        raise ValueError("not an object")
                record, end = scan_json(line, 0)
                if end != len(line):
                    raise ValueError("more than one value")
                if record["type"] == "order":
                    fields = self.parse_order(record)
                else:
                    fields = self.parse_stock_change(record)
            except (KeyError, TypeError, ValueError, StopIteration):
                malformed += 1
            else:
                events.append(fields)
        events.sort(key=itemgetter(0))
        return events, malformed

    def parse_order(self, record: dict[str, object]) -> tuple:
        skus = self.skus
        lines: dict[str, int] = {}
        for line in record["lines"]:
            sku = line["sku"]
            sku = skus.get(sku) or skus.setdefault(sku, intern_sku(sku))
            lines[sku] = lines.get(sku, 0) + int(line["quantity"])
        if not record["id"] or not lines or min(lines.values()) <= 0:
            raise ValueError("an order needs an id, and a positive quantity of something")
        time = to_microseconds(parse_time(record["time"]))
        place = float(record["latitude"]), float(record["longitude"])
        ranking = self.rankings.get(place)
        if ranking is None:
            distances, positions = rank_warehouses(self.places, place)
            positions = self.sequences.setdefault(positions, positions)
            ranking = self.rankings[place] = distances, positions
        service = EXPRESS if record.get("express") else STANDARD
        customer = record.get("customer") or "(unknown)"
        if type(customer) is str:
            customer = self.customers.setdefault(customer, customer)
        return time, record["id"], customer, place, service, lines, ranking

    def parse_stock_change(self, record: dict[str, object]) -> tuple:
        kind, warehouse, quantity = record["type"], record["warehouse"], int(record["quantity"])
        is_positive = quantity > 0 or kind == "correction"
        if kind not in CHANGE_KINDS or warehouse not in self.warehouse_ids or not is_positive:
            raise ValueError(f"not a valid {kind} of {quantity} units in {warehouse}")
        time = to_microseconds(parse_time(record["time"]))
        kind = CHANGE_KINDS[CHANGE_KINDS.index(kind)]
        return time, kind, self.warehouse_ids[warehouse], record["sku"], quantity


def split_blocks(data: mmap.mmap) -> list[tuple[int, int]]:
    """Return the start and end of blocks of whole lines."""
    blocks = []
    start = 0
    size = max(BLOCK_SIZE, len(data) // 8000)  # The numbers of all blocks must fit into a pipe.
    while start < len(data):
        end = data.find(b"\n", start + size) + 1 or len(data)
        blocks.append((start, end))
        start = end
    return blocks


def parse_in_child(
    parser: EventParser,
    data: mmap.mmap,
    blocks: list[tuple[int, int]],
    child: int,
    tasks: int,
    announcements: int,
) -> tuple[int, io.FileIO]:
    """Start a process that parses blocks, and return its id and the pipe with the results.

    It takes the number of the next block from the pipe `tasks`, which all children share, and
    writes this number and its own to `announcements`. So a slow child gets fewer blocks.
    """
    import fcntl

    receiver, sender = os.pipe()
    try:
        fcntl.fcntl(sender, fcntl.F_SETPIPE_SZ, PIPE_SIZE)
    except OSError:
        pass  # It also works with a small pipe.
    process = os.fork()
    if process:
        os.close(sender)
        return process, open(receiver, "rb", buffering=0)
    status = 1
    try:
        os.close(receiver)
        with open(sender, "wb", buffering=0) as pipe:
            while task := os.read(tasks, 4):
                os.write(announcements, task + child.to_bytes(4))
                start, end = blocks[int.from_bytes(task)]
                message = marshal.dumps(parser.parse_block(data[start:end]))
                rest = memoryview(len(message).to_bytes(8) + message)
                while rest:
                    rest = rest[pipe.write(rest) :]
        status = 0
    except BrokenPipeError:
        pass  # The main process has failed and reports that itself.
    except BaseException:
        sys.excepthook(*sys.exc_info())
    finally:
        os._exit(status)


def receive(pipe: io.FileIO, buffer: bytearray) -> tuple[list[tuple], int]:
    """Return the next result from a pipe; the buffer is used again to save memory."""

    def read(size: int) -> memoryview:
        if size > len(buffer):
            buffer.extend(bytes(size - len(buffer)))
        message = rest = memoryview(buffer)[:size]
        while rest:
            count = pipe.readinto(rest)
            if not count:
                raise RuntimeError("a process that parses events has failed")
            rest = rest[count:]
        return message

    with read(8) as head:  # A buffer that is still in use can't grow.
        size = int.from_bytes(head)
    with read(size) as message:
        return marshal.loads(message)


def start_parsing(
    path: object, warehouses: dict[str, Warehouse]
) -> Iterable[tuple[list[tuple], int]]:
    """Return the events and the number of malformed lines of each block of the file.

    The blocks of a large file are parsed by child processes, which start at once.
    """
    parser = EventParser(warehouses)
    if not os.path.getsize(path):
        return []
    with open(path, "rb") as file:
        data = mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ)
    blocks = split_blocks(data)
    if len(blocks) <= 2:
        return (parser.parse_block(data[start:end]) for start, end in blocks)
    tasks, task_sender = os.pipe()
    announced, announcements = os.pipe()
    os.write(task_sender, b"".join(number.to_bytes(4) for number in range(len(blocks))))
    os.close(task_sender)
    children = [
        parse_in_child(parser, data, blocks, child, tasks, announcements)
        for child in range(PARSERS)
    ]
    os.close(announcements)

    def parse_own() -> Iterator[tuple[int, tuple[list[tuple], int]]]:
        """Parse some blocks here, as the children need a while until the first is ready."""
        for _ in range(OWN_BLOCKS):
            if task := os.read(tasks, 4):
                start, end = blocks[int.from_bytes(task)]
                yield int.from_bytes(task), parser.parse_block(data[start:end])
        os.close(tasks)

    return receive_blocks(children, announced, len(blocks), parse_own())


def receive_blocks(
    children: list[tuple[int, io.FileIO]],
    announced: int,
    count: int,
    own_results: Iterable[tuple[int, tuple[list[tuple], int]]],
) -> Iterator[tuple[list[tuple], int]]:
    """Yield the results in the order of the blocks, in which each child also sends its own."""
    buffer = bytearray(2 * BLOCK_SIZE)
    child_of_block: dict[int, int] = {}
    try:
        own = dict(own_results)
        for number in range(count):
            if number in own:
                yield own.pop(number)
                continue
            while number not in child_of_block:
                announcement = os.read(announced, 8)
                if not announcement:
                    raise RuntimeError("the processes that parse events have failed")
                block = int.from_bytes(announcement[:4])
                child_of_block[block] = int.from_bytes(announcement[4:])
            yield receive(children[child_of_block[number]][1], buffer)
    finally:
        os.close(announced)
        for process, pipe in children:
            pipe.close()
            os.waitpid(process, 0)


def read_events(
    path: object,
    warehouses: dict[str, Warehouse],
    on_block: Callable[[list[Event]], None] | None = None,
    blocks: Iterable[tuple[list[tuple], int]] | None = None,
) -> tuple[list[Event], int]:
    """Return the events in the order of their time, and the number of malformed lines.

    Each block of the file is also passed to on_block as soon as it is parsed. `blocks` is the
    result of start_parsing, if that was called before.
    """
    events: list[Event] = []
    malformed = 0
    for block, malformed_here in blocks or start_parsing(path, warehouses):
        events += block
        malformed += malformed_here
        if on_block:
            on_block(block)
    events.sort(key=itemgetter(0))
    return events, malformed


class EarlyStart:
    """Simulates events while later ones are still being parsed.

    The file is roughly in the order of time. We assume that no event is more than
    ASSUMED_LATENESS older than the middle of the block before it. If one is, `failed` is set,
    and the simulation has to be repeated with all events.
    """

    def __init__(self, simulation: Simulation) -> None:
        self.simulation = simulation
        self.pending: list[Event] = []
        self.handled_until: float = -inf  # All events before this time were handled.
        self.failed = False

    def add_block(self, block: list[Event]) -> None:
        if self.failed or not block:
            return
        if block[0][0] < self.handled_until:
            self.failed = True
            return
        self.pending += block
        self.pending.sort(key=itemgetter(0))
        self.handle_until(max(self.handled_until, block[len(block) // 2][0] - ASSUMED_LATENESS))

    def handle_until(self, end: float) -> None:
        handle = self.simulation.handle
        count = bisect_left(self.pending, end, key=itemgetter(0))
        for event in self.pending[:count]:
            handle(event)
        del self.pending[:count]
        self.handled_until = end


def read_table(path: str, *columns: str) -> Iterable[tuple[str | None, ...]]:
    """Return the given columns of a CSV file with a header, with None where a row is short."""
    with open(path, "rb") as file:
        text = file.read().removeprefix(b"\xef\xbb\xbf").decode()
    rows = read_csv(io.StringIO(text, newline=""))
    header = next(rows, [])
    positions = {name: position for position, name in enumerate(header)}
    table = [row for row in rows if row]
    if not table:
        return []
    for row in table:
        if len(row) < len(header):
            row.extend(repeat(None, len(header) - len(row)))
    return map(itemgetter(*[positions[name] for name in columns]), table)


def read_warehouses(
    folder: object, before_stock: Callable[[dict[str, Warehouse]], None] | None = None
) -> dict[str, Warehouse]:
    """Return the warehouses with their stock at the start of the day.

    They are passed to before_stock when all but the stock is known.
    """
    warehouses: dict[str, Warehouse] = {}
    columns = "id", "latitude", "longitude", "seconds_per_line"
    for name, latitude, longitude, seconds in read_table(f"{folder}/warehouses.csv", *columns):
        place = float(latitude), float(longitude)
        warehouses[name] = Warehouse(name, place, int(seconds))
    if before_stock:
        before_stock(warehouses)
    for name, sku, quantity in read_table(f"{folder}/stock.csv", "warehouse", "sku", "quantity"):
        if name in warehouses and quantity and quantity.isdecimal():
            free = warehouses[name].free
            sku = intern_sku(sku)
            free[sku] = free.get(sku, 0) + int(quantity)
    skus = {sku for warehouse in warehouses.values() for sku in warehouse.free}
    for warehouse in warehouses.values():
        warehouse.units_at_start = sum(warehouse.free.values())
        # With an entry for each product, looking one up seldom fails, which would be slow.
        warehouse.free = dict.fromkeys(skus, 0) | warehouse.free
    return warehouses


def describe_orders(simulation: Simulation) -> list[str]:
    late = [
        (-lateness, shipment[0][1], shipment)
        for shipment in simulation.shipments
        # The first condition spares most orders the second one, which takes longer.
        if shipment[2] > PROMISE[EXPRESS]
        and (lateness := shipment[2] - PROMISE[shipment[0][4]]) > 0
    ]
    late.sort(key=itemgetter(0, 1))
    waiting = sum(len(warehouse.waiting) for warehouse in simulation.warehouses.values())
    lines = [
        f"Orders: {len(simulation.shipments)} shipped, {len(late)} of them late, "
        f"{len(simulation.canceled)} canceled, {waiting} still waiting",
        "Late orders",
    ]
    for _, order_id, shipment in late[:ROWS_SHOWN]:
        minutes = shipment.delay // timedelta(minutes=1)
        customer = shipment.order.customer
        lines.append(f"  {order_id} | {customer} | {shipment.warehouse} | {minutes} min late")
    return lines


def median_minutes(durations: list[float]) -> float:
    """Return the median, and only sort what is near it, as a sample shows."""
    half = len(durations) // 2
    sample = sorted(durations[::16])
    low, high = sample[len(sample) * 7 // 16], sample[len(sample) * 9 // 16]
    middle = [duration for duration in durations if low <= duration <= high]
    below = sum([duration < low for duration in durations])
    if not below < half < below + len(middle):
        middle, below = durations, 0  # The sample was misleading.
    middle.sort()
    upper = middle[half - below] / MINUTE
    if len(durations) % 2:
        return upper
    return (middle[half - below - 1] / MINUTE + upper) / 2


def describe_warehouses(simulation: Simulation) -> list[str]:
    durations: dict[str, list[float]] = {name: [] for name in simulation.warehouses}
    for _, warehouse_id, duration in simulation.shipments:
        durations[warehouse_id].append(duration)
    units = {kind: dict.fromkeys(simulation.warehouses, 0) for kind in CHANGE_KINDS}
    for movement in simulation.movements:
        if movement[1] != "shipment":
            _, kind, warehouse_id, _, quantity = movement
            units[kind][warehouse_id] += quantity
    lines = ["Warehouses"]
    for warehouse_id, warehouse in sorted(simulation.warehouses.items()):
        changes = [units[kind][warehouse_id] for kind in CHANGE_KINDS]
        moved = ", ".join(f"{kind} {n:+}" for kind, n in zip(CHANGE_KINDS, changes))
        # Most movements are shipments, so we don't add them up. They are what else has changed.
        at_end = warehouse.stock.total()
        shipped = at_end - warehouse.units_at_start - sum(changes)
        minutes = durations[warehouse_id]
        typical = f"{median_minutes(minutes):.0f} min" if minutes else "-"
        lines.append(f"  {warehouse_id}: {len(minutes)} orders, median {typical}")
        lines.append(f"    {moved}, shipment {shipped:+}, stock at the end {at_end}")
    return lines


def describe_hours(movements: list[StockChange]) -> list[str]:
    units: dict[float, int] = {}
    quantities = list(map(itemgetter(4), movements))
    # The movements are in the order of time, so those of an hour follow each other.
    start = 0
    while start < len(movements):
        hour = movements[start][0] // HOUR
        end = bisect_left(movements, (hour + 1) * HOUR, start, key=itemgetter(0))
        units[hour] = sum(map(abs, quantities[start:end]))
        start = end
    busiest = sorted(units.items(), key=lambda item: (-item[1], item[0]))[:ROWS_SHOWN]
    hours = [(EPOCH + timedelta(hours=hour), n) for hour, n in busiest]
    return ["Busiest hours", *(f"  {hour:%Y-%m-%d %H:%M}: {n} units" for hour, n in hours)]


def main() -> None:
    gc.disable()  # There are no cycles worth collecting.
    folder = sys.argv[1]
    path = f"{folder}/events.jsonl"
    blocks: Iterable[tuple[list[tuple], int]] = ()

    def start_early(warehouses: dict[str, Warehouse]) -> None:
        nonlocal blocks
        blocks = start_parsing(path, warehouses)

    simulation = Simulation(read_warehouses(folder, before_stock=start_early))
    early = EarlyStart(simulation)
    events, malformed = read_events(path, simulation.warehouses, early.add_block, blocks)
    if early.failed:
        simulation = Simulation(read_warehouses(folder))
        for event in events:
            simulation.handle(event)
    else:
        early.handle_until(inf)
    report = [f"Events: {len(events)}, and {malformed} malformed", *describe_orders(simulation)]
    report += describe_warehouses(simulation) + describe_hours(simulation.movements)
    print("\n".join(report), flush=True)
    os._exit(0)  # Freeing all the objects one by one would take a while.


if __name__ == "__main__":
    main()

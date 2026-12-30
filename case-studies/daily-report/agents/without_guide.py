"""Turn a day of web server logs, a customer list and orders into a Markdown report.

This version was written with only report.py and its tests at hand, without the guide.

    python report.py data/ > report.md

The folder holds access.log, customers.csv and orders.jsonl. make_data.py creates an example.
"""

import argparse
import csv
import gc
import heapq
import json
import logging
import math
import multiprocessing
import re
import statistics
import sys
from array import array
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from itertools import compress, pairwise
from multiprocessing.connection import Connection
from operator import itemgetter
from pathlib import Path

logger = logging.getLogger("report")

IGNORED_PATHS = ["/health", "/metrics", "/favicon.ico", "/robots.txt"]
IGNORED = f"(?!(?:{'|'.join(map(re.escape, IGNORED_PATHS))}) )"
# The patterns search a block of many lines at once, so nothing in them may match a line break.
REQUEST = re.compile(
    rf"^(\S+) [A-Z]+ request id=(\w+) method=([A-Z]+ path={IGNORED}\S+) "
    r"status=(\d{3}) ms=([\d.]+) user=(\d+|-)",
    re.MULTILINE,
)
LOG_LINE = re.compile(REQUEST.pattern.replace(IGNORED, ""))
QUERY = re.compile(r"\?.*")
IDENTIFIER = re.compile(r"/(?:\d+|[0-9a-f]{8}-[0-9a-f-]{27})(?=/|$)", re.MULTILINE)
BLOCK_SIZE = 1_000_000  # Bytes of the log to handle at once. Blocks of 4 MB are slower.
WORKERS = 3  # Processes that read the log, while the main process reads the orders.
SMALL_LOG = 2_000_000  # Bytes. Starting processes takes longer than reading such a log.
SLOWEST = 10

# Times are seconds since 1970. The half microsecond makes up for the rounding of floats.
SESSION_GAP = 30 * 60 + 5e-7
ERROR_WINDOW = 5 * 60 + 5e-7
ERROR_LIMIT = 5


@dataclass(slots=True)
class Sessions:
    """The sessions in a part of the log, and when each user came first and last."""

    count: int
    users: array[int]
    first_visits: array[float]
    last_visits: array[float]


@dataclass(slots=True)
class LogSummary:
    """What the report needs to know about the requests in a log."""

    durations: dict[str, array[float]] = field(default_factory=dict)
    """The milliseconds of each request, by endpoint."""
    failures: Counter[str] = field(default_factory=Counter)
    """The number of failed requests, by endpoint."""
    hours: Counter[str] = field(default_factory=Counter)
    slowest: list[tuple[float, str, str]] = field(default_factory=list)
    """The milliseconds, id and path of the slowest requests, the slowest first."""
    visit_times: array[float] = field(default_factory=lambda: array("d"))
    """The time of each request that has a user."""
    visitors: array[int] = field(default_factory=lambda: array("q"))
    """The users who belong to visit_times."""
    sessions: list[Sessions] = field(default_factory=list)
    """The sessions in each part of the log."""
    errors: list[tuple[float, int]] = field(default_factory=list)
    """The time and user of each failed request that has a user."""

    def add(self, other: LogSummary) -> None:
        for endpoint, durations in other.durations.items():
            self.durations.setdefault(endpoint, array("d")).extend(durations)
        self.failures.update(other.failures)
        self.hours.update(other.hours)
        self.slowest += other.slowest
        self.slowest.sort(key=lambda request: (-request[0], request[1]))
        del self.slowest[SLOWEST:]
        self.visit_times += other.visit_times
        self.visitors += other.visitors
        self.sessions += other.sessions
        self.errors += other.errors


@dataclass(slots=True)
class Customer:
    id: int
    name: str
    country: str
    plan: str


@dataclass(slots=True)
class Order:
    id: int
    customer_id: int
    status: str
    total: Decimal


@dataclass(slots=True)
class EndpointStats:
    endpoint: str
    requests: int
    error_rate: float
    p50: float
    p95: float
    p99: float


# Reading


def read_blocks(path: Path, start: int, end: int) -> Iterator[str]:
    """Read the lines that begin between two positions in a file, many lines at a time."""
    with path.open("rb") as file:
        if start > 0:
            file.seek(start - 1)
            file.readline()
        while (left := end - file.tell()) > 0:
            # Reading one byte less makes sure that readline finishes the last line, and no more.
            yield (file.read(min(left, BLOCK_SIZE) - 1) + file.readline()).decode()


def summarize_log(path: Path, start: int, end: int) -> LogSummary:
    summary = LogSummary()
    for block in read_blocks(path, start, end):
        summary.add(summarize_block(block))
    for endpoint, durations in summary.durations.items():
        summary.durations[endpoint] = array("d", sorted(durations))
    summary.sessions = [find_sessions(summary.visit_times, summary.visitors)]
    return summary


def summarize_block(block: str) -> LogSummary:
    """Summarize some lines of the log.

    This handles one column at a time, because that leaves most of the work to C code.
    """
    rows = REQUEST.findall(block)
    if not rows:
        return LogSummary()
    times, ids, targets, statuses, durations, users = zip(*rows, strict=True)
    endpoints = to_endpoints(targets)
    milliseconds = list(map(float, durations))
    failed = [status >= "500" for status in statuses]

    groups: dict[str, list[float]] = defaultdict(list)
    for endpoint, ms in zip(endpoints, milliseconds, strict=True):
        groups[endpoint].append(ms)

    hours: Counter[str] = Counter()
    for hour, count in Counter([time[:13] for time in times]).items():
        hours[f"{datetime.fromisoformat(hour):%Y-%m-%d %H:00}"] += count

    limit = min(heapq.nlargest(SLOWEST, milliseconds))
    slowest = [
        (ms, id, target.partition(" path=")[2])
        for ms, id, target in zip(milliseconds, ids, targets, strict=True)
        if ms >= limit
    ]

    seconds = list(map(datetime.timestamp, map(datetime.fromisoformat, times)))
    has_user = [user != "-" for user in users]
    return LogSummary(
        durations={endpoint: array("d", group) for endpoint, group in groups.items()},
        failures=Counter(compress(endpoints, failed)),
        hours=hours,
        slowest=slowest,
        visit_times=array("d", compress(seconds, has_user)),
        visitors=array("q", map(int, compress(users, has_user))),
        errors=[
            (time, int(user))
            for time, user in compress(zip(seconds, users, strict=True), failed)
            if user != "-"
        ],
    )


def to_endpoints(targets: Iterable[str]) -> list[str]:
    """Replace the identifiers in "GET path=/items/7?page=2", so that requests can be grouped."""
    text = "\n".join(targets)  # One long string takes fewer calls than many short ones.
    return IDENTIFIER.sub("/:id", QUERY.sub("", text)).split("\n")


def start_reading_log(path: Path) -> Callable[[], LogSummary]:
    """Read the log in other processes. Return a function that waits for the result."""
    size = path.stat().st_size
    if size < SMALL_LOG:
        return lambda: summarize_log(path, 0, size)
    # Forked processes start fastest, but not every platform has them.
    method = "fork" if "fork" in multiprocessing.get_all_start_methods() else None
    context = multiprocessing.get_context(method)
    edges = [size * i // WORKERS for i in range(WORKERS + 1)]
    results = []
    for start, end in pairwise(edges):
        # Plain processes start faster than a pool. Daemons don't outlive an error in this one.
        result, sender = context.Pipe(duplex=False)
        context.Process(target=send_summary, args=(sender, path, start, end), daemon=True).start()
        sender.close()  # The worker has its own copy. If it fails, recv raises an EOFError.
        results.append(result)

    def finish() -> LogSummary:
        log = LogSummary()
        for result in results:
            log.add(result.recv())
        return log

    return finish


def send_summary(sender: Connection, path: Path, start: int, end: int) -> None:
    sender.send(summarize_log(path, start, end))


def log_skipped_lines(path: Path) -> None:
    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, 1):
            if not LOG_LINE.match(line):
                logger.debug(f"{path}:{number}: not a request: {line.strip()}")


def read_customers(path: Path) -> dict[int, Customer]:
    with path.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)  # A DictReader would build a dict for every row.
        header = next(rows)
        columns = itemgetter(*map(header.index, ["id", "name", "country", "plan"]))
        customers = {}
        for row in filter(None, rows):
            id, name, country, plan = columns(row)
            customers[int(id)] = Customer(int(id), name, country, plan)
        return customers


def read_orders(path: Path, containing: str = "") -> Iterator[Order]:
    """Read the orders, or only those with a certain text in their line, which is faster."""
    with path.open(encoding="utf-8") as file:
        lines = [line for line in file if containing in line]
    # One call for the whole file is faster than one per line.
    records = json.loads(f"[{','.join(lines)}]", parse_float=Decimal)
    for record in records:
        total = sum([item["price"] * item["quantity"] for item in record["items"]], Decimal(0))
        yield Order(record["id"], record["customer_id"], record["status"], total)


# Analyzing


def endpoint_stats(log: LogSummary) -> list[EndpointStats]:
    """Describe each endpoint that got more than one request, the busiest first."""
    stats = []
    for endpoint, durations in log.durations.items():
        count = len(durations)
        if count < 2:
            continue
        cuts = statistics.quantiles(durations, n=100)
        error_rate = log.failures[endpoint] / count
        name = endpoint.replace(" path=", " ")
        stats.append(EndpointStats(name, count, error_rate, cuts[49], cuts[94], cuts[98]))
    return sorted(stats, key=lambda stat: (-stat.requests, stat.endpoint))


def find_sessions(times: Iterable[float], users: Iterable[int]) -> Sessions:
    """Find the sessions of all users. A pause longer than SESSION_GAP starts a new one."""
    count = 0
    first_visits: dict[int, float] = {}
    last_visits: dict[int, float] = {}
    for time, user in sorted(zip(times, users, strict=True)):
        last_visit = last_visits.get(user)
        if last_visit is None:
            first_visits[user] = time
            count += 1
        elif time - last_visit > SESSION_GAP:
            count += 1
        last_visits[user] = time
    return Sessions(
        count,
        users=array("q", first_visits),
        first_visits=array("d", first_visits.values()),
        last_visits=array("d", last_visits.values()),
    )


def count_sessions(log: LogSummary) -> tuple[int, int]:
    """Count the users and their sessions, by joining the sessions in the parts of the log."""
    count = 0
    last_visits: dict[int, float] = {}
    for part in log.sessions:
        count += part.count
        for user, first_visit in zip(part.users, part.first_visits, strict=True):
            pause = first_visit - last_visits.get(user, -math.inf)
            if pause < 0:
                # The log isn't in order, and the parts overlap. Look at all visits together.
                sessions = find_sessions(log.visit_times, log.visitors)
                return len(sessions.users), sessions.count
            if pause <= SESSION_GAP:
                count -= 1  # The session goes on from one part to the next.
        last_visits.update(zip(part.users, part.last_visits, strict=True))
    return len(last_visits), count


def find_error_bursts(errors: Iterable[tuple[float, int]]) -> list[int]:
    """Find the users who saw ERROR_LIMIT errors within ERROR_WINDOW."""
    times_by_user: dict[int, list[float]] = defaultdict(list)
    for time, user in sorted(errors):
        times_by_user[user].append(time)
    return sorted(
        user
        for user, times in times_by_user.items()
        if any(
            last - first <= ERROR_WINDOW
            for first, last in zip(times, times[ERROR_LIMIT - 1 :], strict=False)
        )
    )


def revenue_by_segment(
    orders: Iterable[Order], customers: dict[int, Customer]
) -> dict[tuple[str, str], Decimal]:
    revenue: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for order in orders:
        customer = customers.get(order.customer_id)
        if customer is None:
            logger.warning("order %s has an unknown customer", order.id)
            continue
        revenue[customer.country, customer.plan] += order.total
    return dict(revenue)


def best_customers(
    orders: Iterable[Order], customers: dict[int, Customer], count: int = 10
) -> list[tuple[Customer, Decimal]]:
    totals: dict[int, Decimal] = defaultdict(Decimal)
    for order in orders:
        if order.customer_id in customers:
            totals[order.customer_id] += order.total
    best = heapq.nlargest(count, totals.items(), key=lambda pair: (pair[1], -pair[0]))
    return [(customers[customer_id], total) for customer_id, total in best]


# Writing


def table(header: list[str], rows: Iterable[Iterable[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def build_report(folder: Path) -> str:
    finish_log = start_reading_log(folder / "access.log")
    if logger.isEnabledFor(logging.DEBUG):
        log_skipped_lines(folder / "access.log")
    customers = read_customers(folder / "customers.csv")
    orders = read_orders(folder / "orders.jsonl", containing='"paid"')
    orders = [order for order in orders if order.status == "paid"]
    revenue = revenue_by_segment(orders, customers)
    best = best_customers(orders, customers)

    log = finish_log()
    users, sessions = count_sessions(log)
    unlucky = find_error_bursts(log.errors)

    sections = [
        "# Daily report",
        f"{log.hours.total():,} requests by {users:,} users in {sessions:,} sessions. "
        f"{len(orders):,} paid orders.",
        "## Endpoints",
        table(
            ["Endpoint", "Requests", "Errors", "p50", "p95", "p99"],
            [
                [
                    stat.endpoint,
                    f"{stat.requests:,}",
                    f"{stat.error_rate:.2%}",
                    *(f"{value:.1f} ms" for value in (stat.p50, stat.p95, stat.p99)),
                ]
                for stat in endpoint_stats(log)
            ],
        ),
        "## Requests per hour",
        table(["Hour", "Requests"], sorted(log.hours.items())),
        "## Slowest requests",
        table(
            ["Id", "Path", "Time"],
            [(id, path, f"{ms:.1f} ms") for ms, id, path in log.slowest],
        ),
        "## Users with many errors in a short time",
        ", ".join(str(user) for user in unlucky) or "None",
        "## Revenue",
        table(
            ["Country", "Plan", "Revenue"],
            [
                (country, plan, f"{total:,.2f}")
                for (country, plan), total in sorted(revenue.items())
            ],
        ),
        "## Best customers",
        table(
            ["Customer", "Country", "Revenue"],
            [(customer.name, customer.country, f"{total:,.2f}") for customer, total in best],
        ),
    ]
    return "\n\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="folder with the three input files")
    parser.add_argument("--verbose", action="store_true", help="also log the lines it skips")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if arguments.verbose else logging.INFO)
    gc.disable()  # The program ends before collecting garbage would pay off.
    sys.stdout.write(build_report(arguments.folder))
    gc.freeze()  # Python still looks for garbage at exit, but it skips frozen objects.


if __name__ == "__main__":
    main()

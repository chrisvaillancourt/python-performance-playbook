"""Turn a day of web server logs, a customer list and orders into a Markdown report.

    python report.py data/ > report.md

The folder holds access.log, customers.csv and orders.jsonl. make_data.py creates an example.
"""

import argparse
import csv
import gc
import heapq
import json
import logging
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

logger = logging.getLogger("report")

LOG_LINE = re.compile(
    r"^(\S+) [A-Z]+ request id=(\w+) method=([A-Z]+) "
    r"path=(\S+) status=(\d{3}) ms=([\d.]+) user=(\d+|-)",
    re.MULTILINE,
)
IDENTIFIER = re.compile(r"/(\d+|[0-9a-f]{8}-[0-9a-f-]{27})(?=/|$)")
IGNORED_PATHS = ["/health", "/metrics", "/favicon.ico", "/robots.txt"]
SESSION_GAP = timedelta(minutes=30)
ERROR_WINDOW = timedelta(minutes=5)
ERROR_LIMIT = 5


@dataclass(slots=True)
class Traffic:
    """What the report says about requests, added up while the log is read.

    There are hundreds of thousands of requests. An object for each of them costs more time than
    everything that the report computes.
    """

    requests: int = 0
    hours: Counter[str] = field(default_factory=Counter)  # The key looks like 2026-12-30T12.
    milliseconds: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    failures: Counter[str] = field(default_factory=Counter)
    visits: dict[str, list[datetime]] = field(default_factory=lambda: defaultdict(list))
    errors: dict[str, list[datetime]] = field(default_factory=lambda: defaultdict(list))
    slowest: list[tuple[float, str, str]] = field(default_factory=list)


@dataclass(slots=True)
class Customer:
    id: int
    name: str
    country: str
    plan: str


@dataclass(slots=True)
class Item:
    sku: str
    quantity: int
    price: Decimal

    @property
    def total(self) -> Decimal:
        return self.price * self.quantity


@dataclass(slots=True)
class Order:
    id: int
    customer_id: int
    time: datetime
    status: str
    items: list[Item]

    @property
    def total(self) -> Decimal:
        return sum((item.total for item in self.items), Decimal(0))


@dataclass(slots=True)
class EndpointStats:
    endpoint: str
    requests: int
    error_rate: float
    p50: float
    p95: float
    p99: float


# Reading


def endpoint(method: str, path: str) -> str:
    """Replace the identifiers in a path, so that requests can be grouped."""
    return f"{method} {IDENTIFIER.sub('/:id', path.partition('?')[0])}"


def read_traffic(path: Path) -> Traffic:
    text = path.read_text(encoding="utf-8")
    if logger.isEnabledFor(logging.DEBUG):
        log_other_lines(path, text)
    traffic = Traffic()
    hours: list[str] = []
    durations: list[tuple[float, str, str]] = []
    for match in LOG_LINE.finditer(text):
        time, id, method, target, status, ms, user = match.groups()
        if target in IGNORED_PATHS:
            continue
        failed = status >= "500"
        name = endpoint(method, target)
        duration = float(ms)
        hours.append(time[:13])
        durations.append((-duration, id, target))
        traffic.milliseconds[name].append(duration)
        if failed:
            traffic.failures[name] += 1
        if user != "-":
            moment = datetime.fromisoformat(time)
            traffic.visits[user].append(moment)
            if failed:
                traffic.errors[user].append(moment)
    traffic.requests = len(hours)
    traffic.hours.update(hours)
    traffic.slowest = heapq.nsmallest(10, durations)
    return traffic


def log_other_lines(path: Path, text: str) -> None:
    for number, line in enumerate(text.splitlines(), 1):
        if not LOG_LINE.match(line):
            logger.debug("%s:%s: not a request: %s", path, number, line.strip())


def read_customers(path: Path) -> dict[int, Customer]:
    with path.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        header = next(rows)
        id, name, country, plan = map(header.index, ["id", "name", "country", "plan"])
        return {
            int(row[id]): Customer(int(row[id]), row[name], row[country], row[plan]) for row in rows
        }


def read_orders(path: Path) -> Iterator[Order]:
    decode = json.JSONDecoder(parse_float=Decimal).decode
    with path.open(encoding="utf-8") as file:
        for line in file:
            record = decode(line)
            items = [Item(item["sku"], item["quantity"], item["price"]) for item in record["items"]]
            yield Order(
                id=record["id"],
                customer_id=record["customer_id"],
                time=datetime.fromisoformat(record["time"]),
                status=record["status"],
                items=items,
            )


# Analyzing


def percentiles(values: list[float], *wanted: int) -> list[float]:
    """Return the wanted ones of the numbers in `statistics.quantiles(values, n=100)`."""
    ordered = sorted(values)
    steps = len(ordered) + 1
    result = []
    for percent in wanted:
        index = min(max(percent * steps // 100, 1), len(ordered) - 1)
        rest = percent * steps - index * 100
        result.append((ordered[index - 1] * (100 - rest) + ordered[index] * rest) / 100)
    return result


def endpoint_stats(traffic: Traffic) -> list[EndpointStats]:
    """Describe each endpoint that got more than one request, the busiest first."""
    stats = []
    for name, times in traffic.milliseconds.items():
        if len(times) < 2:
            continue
        p50, p95, p99 = percentiles(times, 50, 95, 99)
        error_rate = traffic.failures[name] / len(times)
        stats.append(EndpointStats(name, len(times), error_rate, p50, p95, p99))
    return sorted(stats, key=lambda stat: (-stat.requests, stat.endpoint))


def count_sessions(visits: list[datetime]) -> int:
    """Count the visits of one user. A pause longer than SESSION_GAP starts a new one."""
    sessions = 1
    for before, after in pairwise(sorted(visits)):
        if after - before > SESSION_GAP:
            sessions += 1
    return sessions


def had_error_burst(errors: list[datetime]) -> bool:
    """Tell whether a user saw ERROR_LIMIT errors within ERROR_WINDOW."""
    errors = sorted(errors)
    last = ERROR_LIMIT - 1
    return any(errors[i + last] - errors[i] <= ERROR_WINDOW for i in range(len(errors) - last))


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
    best = heapq.nsmallest(count, totals.items(), key=lambda pair: (-pair[1], pair[0]))
    return [(customers[customer_id], total) for customer_id, total in best]


# Writing


def table(header: list[str], rows: Iterable[Iterable[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def build_report(folder: Path) -> str:
    traffic = read_traffic(folder / "access.log")
    customers = read_customers(folder / "customers.csv")
    orders = [order for order in read_orders(folder / "orders.jsonl") if order.status == "paid"]
    sessions = sum([count_sessions(visits) for visits in traffic.visits.values()])
    unlucky = sorted(
        [int(user) for user, times in traffic.errors.items() if had_error_burst(times)]
    )

    sections = [
        "# Daily report",
        f"{traffic.requests:,} requests by {len(traffic.visits):,} users in {sessions:,} sessions. "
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
                for stat in endpoint_stats(traffic)
            ],
        ),
        "## Requests per hour",
        table(
            ["Hour", "Requests"],
            [
                (f"{hour.replace('T', ' ')}:00", count)
                for hour, count in sorted(traffic.hours.items())
            ],
        ),
        "## Slowest requests",
        table(
            ["Id", "Path", "Time"],
            [(id, path, f"{-minus_ms:.1f} ms") for minus_ms, id, path in traffic.slowest],
        ),
        "## Users with many errors in a short time",
        ", ".join(str(user) for user in unlucky) or "None",
        "## Revenue",
        table(
            ["Country", "Plan", "Revenue"],
            [
                (country, plan, f"{total:,.2f}")
                for (country, plan), total in sorted(revenue_by_segment(orders, customers).items())
            ],
        ),
        "## Best customers",
        table(
            ["Customer", "Country", "Revenue"],
            [
                (customer.name, customer.country, f"{total:,.2f}")
                for customer, total in best_customers(orders, customers)
            ],
        ),
    ]
    return "\n\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="folder with the three input files")
    parser.add_argument("--verbose", action="store_true", help="also log the lines it skips")
    arguments = parser.parse_args()
    gc.disable()  # The program is short, and everything it loads stays until the end.
    logging.basicConfig(level=logging.DEBUG if arguments.verbose else logging.INFO)
    sys.stdout.write(build_report(arguments.folder))


if __name__ == "__main__":
    main()

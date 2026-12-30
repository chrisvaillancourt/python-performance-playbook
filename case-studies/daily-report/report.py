"""Turn a day of web server logs, a customer list and orders into a Markdown report.

    python report.py data/ > report.md

The folder holds access.log, customers.csv and orders.jsonl. make_data.py creates an example.
"""

import argparse
import csv
import json
import logging
import re
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

logger = logging.getLogger("report")

LOG_LINE = re.compile(
    r"(?P<time>\S+) (?P<level>[A-Z]+) request id=(?P<id>\w+) method=(?P<method>[A-Z]+) "
    r"path=(?P<path>\S+) status=(?P<status>\d{3}) ms=(?P<ms>[\d.]+) user=(?P<user>\d+|-)"
)
IDENTIFIER = re.compile(r"/(\d+|[0-9a-f]{8}-[0-9a-f-]{27})(?=/|$)")
IGNORED_PATHS = ["/health", "/metrics", "/favicon.ico", "/robots.txt"]
SESSION_GAP = timedelta(minutes=30)
ERROR_WINDOW = timedelta(minutes=5)
ERROR_LIMIT = 5


@dataclass(frozen=True)
class Request:
    time: datetime
    id: str
    method: str
    path: str
    status: int
    ms: float
    user: int | None

    @property
    def endpoint(self) -> str:
        """The path with identifiers replaced, so that requests can be grouped."""
        path = self.path.split("?")[0]
        return f"{self.method} {IDENTIFIER.sub('/:id', path)}"

    @property
    def failed(self) -> bool:
        return self.status >= 500


@dataclass(frozen=True)
class Customer:
    id: int
    name: str
    country: str
    plan: str


@dataclass(frozen=True)
class Item:
    sku: str
    quantity: int
    price: Decimal

    @property
    def total(self) -> Decimal:
        return self.price * self.quantity


@dataclass(frozen=True)
class Order:
    id: int
    customer_id: int
    time: datetime
    status: str
    items: list[Item]

    @property
    def total(self) -> Decimal:
        return sum((item.total for item in self.items), Decimal(0))


@dataclass(frozen=True)
class EndpointStats:
    endpoint: str
    requests: int
    error_rate: float
    p50: float
    p95: float
    p99: float


# Reading


def read_requests(path: Path) -> Iterator[Request]:
    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, 1):
            match = LOG_LINE.match(line)
            if match is None:
                logger.debug(f"{path}:{number}: not a request: {line.strip()}")
                continue
            if match["path"] in IGNORED_PATHS:
                continue
            yield Request(
                time=datetime.fromisoformat(match["time"]),
                id=match["id"],
                method=match["method"],
                path=match["path"],
                status=int(match["status"]),
                ms=float(match["ms"]),
                user=None if match["user"] == "-" else int(match["user"]),
            )


def read_customers(path: Path) -> dict[int, Customer]:
    with path.open(encoding="utf-8", newline="") as file:
        return {
            int(row["id"]): Customer(int(row["id"]), row["name"], row["country"], row["plan"])
            for row in csv.DictReader(file)
        }


def read_orders(path: Path) -> Iterator[Order]:
    with path.open(encoding="utf-8") as file:
        for line in file:
            record = json.loads(line, parse_float=Decimal)
            items = [Item(item["sku"], item["quantity"], item["price"]) for item in record["items"]]
            yield Order(
                id=record["id"],
                customer_id=record["customer_id"],
                time=datetime.fromisoformat(record["time"]),
                status=record["status"],
                items=items,
            )


# Analyzing


def endpoint_stats(requests: Iterable[Request]) -> list[EndpointStats]:
    """Describe each endpoint that got more than one request, the busiest first."""
    groups: dict[str, list[Request]] = defaultdict(list)
    for request in requests:
        groups[request.endpoint].append(request)
    stats = []
    for endpoint, group in groups.items():
        if len(group) < 2:
            continue
        cuts = statistics.quantiles([request.ms for request in group], n=100)
        failures = sum(request.failed for request in group)
        error_rate = failures / len(group)
        stats.append(EndpointStats(endpoint, len(group), error_rate, cuts[49], cuts[94], cuts[98]))
    return sorted(stats, key=lambda stat: (-stat.requests, stat.endpoint))


def requests_per_hour(requests: Iterable[Request]) -> list[tuple[str, int]]:
    hours = Counter(request.time.strftime("%Y-%m-%d %H:00") for request in requests)
    return sorted(hours.items())


def slowest_requests(requests: Iterable[Request], count: int = 10) -> list[Request]:
    return sorted(requests, key=lambda request: (-request.ms, request.id))[:count]


def group_by_user(requests: Iterable[Request]) -> dict[int, list[Request]]:
    users: dict[int, list[Request]] = defaultdict(list)
    for request in requests:
        if request.user is not None:
            users[request.user].append(request)
    for group in users.values():
        group.sort(key=lambda request: request.time)
    return users


def count_sessions(requests: list[Request]) -> int:
    """Count the visits of one user. A pause longer than SESSION_GAP starts a new one."""
    sessions = 1
    for i in range(1, len(requests)):
        if requests[i].time - requests[i - 1].time > SESSION_GAP:
            sessions += 1
    return sessions


def had_error_burst(requests: list[Request]) -> bool:
    """Tell whether a user saw ERROR_LIMIT errors within ERROR_WINDOW."""
    window: list[datetime] = []
    for request in requests:
        if not request.failed:
            continue
        window.append(request.time)
        while request.time - window[0] > ERROR_WINDOW:
            window.pop(0)
        if len(window) >= ERROR_LIMIT:
            return True
    return False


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
    best = sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))[:count]
    return [(customers[customer_id], total) for customer_id, total in best]


# Writing


def table(header: list[str], rows: Iterable[Iterable[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def build_report(folder: Path) -> str:
    requests = list(read_requests(folder / "access.log"))
    customers = read_customers(folder / "customers.csv")
    orders = [order for order in read_orders(folder / "orders.jsonl") if order.status == "paid"]
    users = group_by_user(requests)
    sessions = sum(count_sessions(group) for group in users.values())
    unlucky = sorted(user for user, group in users.items() if had_error_burst(group))

    sections = [
        "# Daily report",
        f"{len(requests):,} requests by {len(users):,} users in {sessions:,} sessions. "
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
                for stat in endpoint_stats(requests)
            ],
        ),
        "## Requests per hour",
        table(["Hour", "Requests"], requests_per_hour(requests)),
        "## Slowest requests",
        table(
            ["Id", "Path", "Time"],
            [(slow.id, slow.path, f"{slow.ms:.1f} ms") for slow in slowest_requests(requests)],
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
    logging.basicConfig(level=logging.DEBUG if arguments.verbose else logging.INFO)
    sys.stdout.write(build_report(arguments.folder))


if __name__ == "__main__":
    main()

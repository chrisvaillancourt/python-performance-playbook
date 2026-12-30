"""Turn a day of web server logs, a customer list and orders into a Markdown report.

This version was written with nothing but the guide, report.py and its tests at hand.

    python report.py data/ > report.md

The folder holds access.log, customers.csv and orders.jsonl. make_data.py creates an example.
"""

import argparse
import csv
import gc
import heapq
import json
import logging
import multiprocessing
import os
import re
import statistics
import sys
from array import array
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from itertools import chain, compress, pairwise, repeat
from operator import itemgetter
from pathlib import Path
from typing import NamedTuple

logger = logging.getLogger("report")

LOG_LINE = re.compile(
    # The possessive "++" doesn't remember where it could backtrack to, which is faster.
    r"^(?P<time>\S++) [A-Z]++ request id=(?P<id>\w++) method=(?P<method>[A-Z]++) "
    r"path=(?P<path>\S++) status=(?P<status>\d{3}) ms=(?P<ms>[\d.]++) user=(?P<user>\d++|-)",
    re.MULTILINE,
)
QUERY = re.compile(r"\?.*")
IDENTIFIER = re.compile(r"/(\d+|[0-9a-f]{8}-[0-9a-f-]{27})(?=/|$)", re.MULTILINE)
IGNORED_PATHS = {"/health", "/metrics", "/favicon.ico", "/robots.txt"}
SESSION_GAP = 30 * 60  # Seconds
ERROR_WINDOW = 5 * 60
ERROR_LIMIT = 5
SLOWEST_COUNT = 10
MAX_WORKERS = 4
MIN_PART_SIZE = 1_000_000  # Bytes. Starting a worker for less costs more than it saves.


class SlowRequest(NamedTuple):
    ms: float
    id: str
    path: str


@dataclass(slots=True)
class LogSummary:
    """What the report needs to know about the requests in the log."""

    hours: Counter[str]  # The number of requests by hour, as "2026-12-30T12"
    durations: dict[str, list[float]]  # The milliseconds of each request, by endpoint
    failures: Counter[str]  # The number of failed requests by endpoint
    slowest: list[SlowRequest]
    # The time and user of each request with a known user. Arrays are cheap to send to a process.
    visit_times: array[float]
    visit_users: array[int]
    failed_visits: list[tuple[float, int]]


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


def split_file(path: Path, max_count: int) -> list[tuple[int, int]]:
    """Return the start and end of parts of similar size that consist of whole lines."""
    with path.open("rb") as file:
        size = file.seek(0, os.SEEK_END)
        count = min(size // MIN_PART_SIZE + 1, max_count)
        ends = []
        for i in range(1, count):
            file.seek(size * i // count)
            file.readline()
            ends.append(file.tell())
    return list(pairwise([0, *ends, size]))


def read_log_part(path: Path, start: int, end: int) -> LogSummary:
    with path.open("rb") as file:
        file.seek(start)
        return summarize_log(file.read(end - start).decode("utf-8"))


def merge_summaries(parts: list[LogSummary]) -> LogSummary:
    durations = defaultdict(list)
    for part in parts:
        for endpoint, values in part.durations.items():
            durations[endpoint] += values
    return LogSummary(
        hours=sum((part.hours for part in parts), Counter()),
        durations=durations,
        failures=sum((part.failures for part in parts), Counter()),
        slowest=slowest_requests(chain.from_iterable(part.slowest for part in parts)),
        visit_times=sum((part.visit_times for part in parts), array("d")),
        visit_users=sum((part.visit_users for part in parts), array("q")),
        failed_visits=list(chain.from_iterable(part.failed_visits for part in parts)),
    )


def summarize_log(text: str) -> LogSummary:
    # The steps go through whole columns, because that keeps most of the loops in C.
    # row[3] is the path.
    rows = [row for row in LOG_LINE.findall(text) if row[3] not in IGNORED_PATHS]
    if not rows:
        return LogSummary(Counter(), {}, Counter(), [], array("d"), array("q"), [])
    times, ids, methods, paths, statuses, ms, users = zip(*rows, strict=True)
    endpoints = find_endpoints(methods, paths)
    ms = list(map(float, ms))
    durations = defaultdict(list)
    for endpoint, duration in zip(endpoints, ms, strict=True):
        durations[endpoint].append(duration)
    for values in durations.values():
        values.sort()  # Merging sorted parts is cheaper than sorting everything later.
    known = [user != "-" for user in users]
    failed = [status >= "500" for status in statuses]
    failed_and_known = [a and b for a, b in zip(failed, known, strict=True)]
    limit = min(heapq.nlargest(SLOWEST_COUNT, ms))
    return LogSummary(
        hours=Counter([time[:13] for time in times]),
        durations=durations,
        failures=Counter(compress(endpoints, failed)),
        slowest=slowest_requests(
            # Only requests within the limit can matter. This saves most of the sorting.
            [SlowRequest(*row) for row in zip(ms, ids, paths, strict=True) if row[0] >= limit]
        ),
        visit_times=array("d", parse_times(compress(times, known))),
        visit_users=array("q", map(int, compress(users, known))),
        failed_visits=list(
            zip(
                parse_times(compress(times, failed_and_known)),
                map(int, compress(users, failed_and_known)),
                strict=True,
            )
        ),
    )


def parse_times(texts: Iterable[str]) -> list[float]:
    return [datetime.fromisoformat(text).timestamp() for text in texts]


def find_endpoints(methods: Iterable[str], paths: Iterable[str]) -> list[str]:
    """Replace the identifiers in all paths at once, so that requests can be grouped."""
    lines = "\n".join([f"{method} {path}" for method, path in zip(methods, paths, strict=True)])
    return IDENTIFIER.sub("/:id", QUERY.sub("", lines)).split("\n")


def log_skipped_lines(path: Path) -> None:
    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, 1):
            if LOG_LINE.match(line):
                continue
            logger.debug("%s:%s: not a request: %s", path, number, line.strip())


def read_customers(path: Path) -> dict[int, Customer]:
    with path.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        header = next(rows)
        columns = itemgetter(*map(header.index, ["id", "name", "country", "plan"]))
        customers = [
            Customer(int(number), name, country, plan)
            for number, name, country, plan in map(columns, filter(None, rows))
        ]
    return {customer.id: customer for customer in customers}


def read_orders(path: Path) -> Iterator[Order]:
    # json.loads with an option creates a new decoder for each call.
    decode = json.JSONDecoder(parse_float=Decimal).decode
    with path.open(encoding="utf-8") as file:
        for line in file:
            record = decode(line)
            prices = [item["price"] * item["quantity"] for item in record["items"]]
            yield Order(
                id=record["id"],
                customer_id=record["customer_id"],
                status=record["status"],
                total=sum(prices, Decimal(0)),
            )


# Analyzing


def endpoint_stats(log: LogSummary) -> list[EndpointStats]:
    """Describe each endpoint that got more than one request, the busiest first."""
    stats = []
    for endpoint, durations in log.durations.items():
        if len(durations) < 2:
            continue
        cuts = statistics.quantiles(durations, n=100)
        error_rate = log.failures[endpoint] / len(durations)
        stats.append(
            EndpointStats(endpoint, len(durations), error_rate, cuts[49], cuts[94], cuts[98])
        )
    return sorted(stats, key=lambda stat: (-stat.requests, stat.endpoint))


def requests_per_hour(log: LogSummary) -> list[tuple[str, int]]:
    return [(f"{hour.replace('T', ' ')}:00", count) for hour, count in sorted(log.hours.items())]


def slowest_requests(requests: Iterable[SlowRequest]) -> list[SlowRequest]:
    return heapq.nsmallest(SLOWEST_COUNT, requests, key=lambda request: (-request.ms, request.id))


def count_sessions(log: LogSummary) -> tuple[int, int]:
    """Count the users and their sessions. A pause longer than SESSION_GAP starts a new one."""
    last_visit: dict[int, float] = {}
    pauses = 0
    for time, user in sorted(zip(log.visit_times, log.visit_users, strict=True)):
        if user in last_visit and time - last_visit[user] > SESSION_GAP:
            pauses += 1
        last_visit[user] = time
    return len(last_visit), len(last_visit) + pauses


def users_with_error_burst(failed_visits: Iterable[tuple[float, int]]) -> list[int]:
    """Find the users who saw ERROR_LIMIT errors within ERROR_WINDOW."""
    errors: dict[int, list[float]] = defaultdict(list)
    for time, user in sorted(failed_visits):
        errors[user].append(time)
    return sorted(
        user
        for user, times in errors.items()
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
        totals[order.customer_id] += order.total
    known = [pair for pair in totals.items() if pair[0] in customers]
    best = heapq.nsmallest(count, known, key=lambda pair: (-pair[1], pair[0]))
    return [(customers[customer_id], total) for customer_id, total in best]


# Writing


def table(header: list[str], rows: Iterable[Iterable[object]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def build_report(folder: Path) -> str:
    log_path = folder / "access.log"
    if logger.isEnabledFor(logging.DEBUG):
        log_skipped_lines(log_path)
    parts = split_file(log_path, MAX_WORKERS)
    # "fork" starts faster than the default, and is safe while there are no other threads.
    with ProcessPoolExecutor(MAX_WORKERS, multiprocessing.get_context("fork")) as pool:
        # Processes summarize the parts of a large log while this one reads the other files.
        parallel_map = pool.map if len(parts) > 1 else map
        summaries = parallel_map(read_log_part, repeat(log_path), *zip(*parts, strict=True))
        customers = read_customers(folder / "customers.csv")
        orders = [order for order in read_orders(folder / "orders.jsonl") if order.status == "paid"]
        revenue = revenue_by_segment(orders, customers)
        best = best_customers(orders, customers)
        log = merge_summaries(list(summaries))
    users, sessions = count_sessions(log)
    unlucky = users_with_error_burst(log.failed_visits)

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
        table(["Hour", "Requests"], requests_per_hour(log)),
        "## Slowest requests",
        table(
            ["Id", "Path", "Time"],
            [(slow.id, slow.path, f"{slow.ms:.1f} ms") for slow in log.slowest],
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
    gc.disable()  # The program builds large structures without cycles, and then exits.
    sys.stdout.write(build_report(arguments.folder))


if __name__ == "__main__":
    main()

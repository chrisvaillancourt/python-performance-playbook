import hashlib
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import make_data
import pytest
import report as original
import report_fast
import report_parallel

NOON = datetime(2026, 12, 30, 12, tzinfo=UTC)


@pytest.fixture(
    params=[original, report_fast, report_parallel], ids=["original", "fast", "parallel"]
)
def report(request: pytest.FixtureRequest) -> ModuleType:
    return request.param


def log_line(
    minute: float = 0,
    path: str = "/api/items/7",
    status: int = 200,
    ms: float = 10,
    user: int | str = 1,
) -> str:
    time = (NOON + timedelta(minutes=minute)).isoformat(timespec="milliseconds")
    time = time.replace("+00:00", "Z")
    return f"{time} INFO request id=a1 method=GET path={path} status={status} ms={ms} user={user}\n"


def write_folder(folder: Path, log: list[str], orders: list[dict]) -> Path:
    (folder / "access.log").write_text("".join(log), encoding="utf-8")
    (folder / "customers.csv").write_text(
        'id,name,email,country,plan\n1,"Doe, Jane",j@example.com,CA,pro\n'
        "2,Émile,e@example.com,FR,free\n3,Ann,a@example.com,CA,pro\n",
        encoding="utf-8",
    )
    lines = [json.dumps(order) + "\n" for order in orders]
    (folder / "orders.jsonl").write_text("".join(lines), encoding="utf-8")
    return folder


def order(number: int, customer: int, *prices: float, status: str = "paid") -> dict:
    items = [{"sku": "A", "quantity": 2, "price": price} for price in prices]
    time = NOON.isoformat()
    return {"id": number, "customer_id": customer, "time": time, "status": status, "items": items}


def section(text: str, title: str) -> list[str]:
    """Return the lines below a heading. For a table, leave out its header."""
    lines = text.partition(f"## {title}\n\n")[2].partition("\n\n")[0].splitlines()
    return lines[2:] if lines[0].startswith("|") else lines


def test_requests_are_grouped_by_endpoint(report: ModuleType, tmp_path: Path) -> None:
    log = [
        *[log_line(path=f"/api/items/{i}/reviews?page={i}", ms=i + 1) for i in range(100)],
        log_line(path="/api/items/5/reviews", ms=101, status=503),
        log_line(path="/users/0a1b2c3d-0000-4000-8000-0123456789ab", ms=1),
        log_line(path="/users/12", ms=2),
        log_line(path="/once"),
        log_line(path="/health"),
        "2026-12-30T12:00:00Z WARNING something else\n",
    ]
    text = report.build_report(write_folder(tmp_path, log, []))
    assert section(text, "Endpoints") == [
        "| GET /api/items/:id/reviews | 101 | 0.99% | 51.0 ms | 96.9 ms | 101.0 ms |",
        "| GET /users/:id | 2 | 0.00% | 1.5 ms | 2.9 ms | 3.0 ms |",
    ]
    assert text.splitlines()[2].startswith("104 requests by 1 users in 1 sessions.")


def test_requests_are_counted_by_hour(report: ModuleType, tmp_path: Path) -> None:
    log = [log_line(0), log_line(59.9), log_line(60, user="-")]
    text = report.build_report(write_folder(tmp_path, log, []))
    assert section(text, "Requests per hour") == [
        "| 2026-12-30 12:00 | 2 |",
        "| 2026-12-30 13:00 | 1 |",
    ]


def test_slowest_requests_come_first(report: ModuleType, tmp_path: Path) -> None:
    log = [log_line(path=f"/{ms}", ms=ms) for ms in range(20)]
    text = report.build_report(write_folder(tmp_path, log, []))
    slowest = section(text, "Slowest requests")
    assert len(slowest) == 10
    assert slowest[:2] == ["| a1 | /19 | 19.0 ms |", "| a1 | /18 | 18.0 ms |"]


@pytest.mark.parametrize(("pause", "sessions"), [(30, 1), (30.1, 2)])
def test_a_long_pause_starts_a_session(
    report: ModuleType, tmp_path: Path, pause: float, sessions: int
) -> None:
    log = [log_line(pause), log_line(0)]  # The order in the file doesn't matter.
    text = report.build_report(write_folder(tmp_path, log, []))
    assert f"in {sessions} sessions" in text


@pytest.mark.parametrize(("step", "found"), [(1.25, "4"), (1.3, "None")])
def test_error_bursts(report: ModuleType, tmp_path: Path, step: float, found: str) -> None:
    log = [log_line(i * step, status=500, user=4) for i in range(5)]
    log += [log_line(i, status=404, user=5) for i in range(5)]
    text = report.build_report(write_folder(tmp_path, log, []))
    assert section(text, "Users with many errors in a short time") == [found]


def test_revenue_is_exact(report: ModuleType, tmp_path: Path) -> None:
    orders = [
        order(1, 1, 0.1, 0.2),
        order(2, 3, 1000.05),
        order(3, 2, 5.0),
        order(4, 2, 7.0, status="cancelled"),
        order(5, 99, 7.0),
    ]
    text = report.build_report(write_folder(tmp_path, [log_line()], orders))
    assert "4 paid orders" in text
    assert section(text, "Revenue") == ["| CA | pro | 2,000.70 |", "| FR | free | 10.00 |"]
    assert section(text, "Best customers") == [
        "| Ann | CA | 2,000.10 |",
        "| Émile | FR | 10.00 |",
        "| Doe, Jane | CA | 0.60 |",
    ]
    customers = report.read_customers(tmp_path / "customers.csv")
    paid = [item for item in report.read_orders(tmp_path / "orders.jsonl") if item.status == "paid"]
    assert report.revenue_by_segment(paid, customers)["CA", "pro"] == Decimal("2000.7")


def test_the_report_of_generated_data_stays_the_same(report: ModuleType, tmp_path: Path) -> None:
    make_data.main(tmp_path, scale=0.02)
    text = report.build_report(tmp_path)
    digest = hashlib.sha256(text.encode()).hexdigest()
    assert digest.startswith("b570d47e9b713f7b5850438782976259")

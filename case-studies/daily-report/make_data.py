"""Write example input for report.py. The same arguments always give the same files.

python make_data.py FOLDER [SCALE]    # SCALE 1 is 200,000 log lines and 30,000 orders
"""

import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

START = datetime(2026, 12, 30, tzinfo=UTC)
PATHS = ["/", "/api/items", "/api/items/{}", "/api/items/{}/reviews", "/cart", "/checkout"]
PATHS += ["/search?q={}", "/users/{}/orders/{}", "/health", "/metrics"]
WEIGHTS = [10, 12, 30, 8, 9, 3, 12, 6, 8, 2]


def write_log(path: Path, lines: int, users: int, source: random.Random) -> None:
    unlucky = set(source.sample(range(users), max(1, users // 200)))
    with path.open("w", encoding="utf-8") as file:
        for number in range(lines):
            time = START + timedelta(seconds=number * 86_400 / lines, milliseconds=number % 997)
            if source.random() < 0.01:
                file.write(f"{time:%Y-%m-%dT%H:%M:%S}Z WARNING cache miss rate is high\n")
                continue
            user = source.randrange(users) if source.random() < 0.9 else None
            (template,) = source.choices(PATHS, WEIGHTS)
            target = template.format(source.randrange(50_000), source.randrange(90_000))
            failed = source.random() < (0.9 if user in unlucky else 0.004)
            status = 503 if failed else source.choice([200, 200, 200, 200, 304, 404])
            method = "POST" if target == "/checkout" else "GET"
            file.write(
                f"{time.isoformat(timespec='milliseconds').replace('+00:00', 'Z')} INFO request "
                f"id={source.getrandbits(48):012x} method={method} path={target} status={status} "
                f"ms={source.lognormvariate(3, 0.8):.1f} user={'-' if user is None else user}\n"
            )


def write_customers(path: Path, count: int, source: random.Random) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        file.write("id,name,email,country,plan,signed_up\n")
        for i in range(count):
            country = source.choice(["CA", "DE", "FR", "GB", "JP", "US"])
            plan = source.choice(["free", "pro", "team"])
            day = START - timedelta(days=source.randrange(2000))
            file.write(f'{i},"Customer, {i}",c{i}@example.com,{country},{plan},{day:%Y-%m-%d}\n')


def write_orders(path: Path, count: int, customers: int, source: random.Random) -> None:
    with path.open("w", encoding="utf-8") as file:
        for i in range(count):
            items = [
                {
                    "sku": f"SKU-{source.randrange(5000)}",
                    "quantity": source.randint(1, 4),
                    "price": source.randrange(100, 20_000) / 100,
                }
                for _ in range(source.randint(1, 5))
            ]
            order = {
                "id": i,
                "customer_id": source.randrange(customers),
                "time": (START + timedelta(seconds=source.randrange(86_400))).isoformat(),
                "status": source.choice(["paid", "paid", "paid", "cancelled"]),
                "items": items,
            }
            file.write(json.dumps(order) + "\n")


def main(folder: Path, scale: float = 1) -> None:
    source = random.Random(1)
    folder.mkdir(parents=True, exist_ok=True)
    users = max(10, int(20_000 * scale))
    write_log(folder / "access.log", int(200_000 * scale), users, source)
    write_customers(folder / "customers.csv", users, source)
    write_orders(folder / "orders.jsonl", int(30_000 * scale), users, source)


if __name__ == "__main__":
    main(Path(sys.argv[1]), *map(float, sys.argv[2:]))

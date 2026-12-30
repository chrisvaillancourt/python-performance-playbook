"""The program under the profilers: some JSON, and many calls to a small Python function."""

import json
import sys
import time


def score(value: int) -> int:
    total = 0
    for i in range(value % 200):
        total += i * i % 7
    return total


def normalize(value: int) -> int:
    return abs(value)


def main() -> int:
    rows = [json.dumps({"value": i, "name": f"user{i}"}) for i in range(40_000)]
    records = [json.loads(row) for row in rows]
    small = sum([normalize(record["value"]) for record in records for _ in range(5)])
    return small + sum([score(record["value"]) for record in records[:16_000]])


if __name__ == "__main__":
    start = time.perf_counter()
    result = main()
    print("workload", result, time.perf_counter() - start, file=sys.stderr)

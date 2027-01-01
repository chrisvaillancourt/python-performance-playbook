"""Build 20,000 records while tracemalloc is off, on, and on with long tracebacks."""

import threading
import tracemalloc


def build() -> int:
    return len([{"id": i, "name": f"user{i}", "tags": [i]} for i in range(20_000)])


def call_from(depth: int) -> int:
    return call_from(depth - 1) if depth else build()


def run(frames: int, depth: int) -> int:
    """Build below some calls. A new thread starts with an empty stack."""
    results: list[int] = []
    thread = threading.Thread(target=lambda: results.append(call_from(depth)))
    if frames:
        tracemalloc.start(frames)
    try:
        thread.start()
        thread.join()
    finally:
        tracemalloc.stop()
    return results[0]


VARIANTS = {
    "off": lambda: run(0, 0),
    "tracemalloc.start()": lambda: run(1, 0),
    "tracemalloc.start(25)": lambda: run(25, 0),
    "tracemalloc.start(25), 30 calls deep": lambda: run(25, 30),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

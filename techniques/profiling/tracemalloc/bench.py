"""Build 20,000 records while tracemalloc is off, on, and on with deep tracebacks."""

import tracemalloc


def build() -> int:
    return len([{"id": i, "name": f"user{i}", "tags": [i]} for i in range(20_000)])


def trace(frames: int) -> int:
    tracemalloc.start(frames)
    try:
        return build()
    finally:
        tracemalloc.stop()


VARIANTS = {
    "off": build,
    "tracemalloc.start()": lambda: trace(1),
    "tracemalloc.start(25)": lambda: trace(25),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

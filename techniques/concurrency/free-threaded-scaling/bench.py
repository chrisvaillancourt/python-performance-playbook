"""Split one CPU-bound job over 1, 2 or 4 threads. Each thread uses only its own data."""

from concurrent.futures import ThreadPoolExecutor

STEPS = 400_000


def work(steps: int) -> int:
    total = 0
    for i in range(steps):
        x = i & 1023  # Large integers cost more, so keep them small in every thread.
        total += x * x & 7
    return total


def split(threads: int) -> int:
    with ThreadPoolExecutor(threads) as pool:
        return len(list(pool.map(work, [STEPS // threads] * threads))) // threads


VARIANTS = {
    "1 thread": lambda: split(1),
    "2 threads": lambda: split(2),
    "4 threads": lambda: split(4),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

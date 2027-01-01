"""Split the CPU time of the echo servers in bench.py into the kernel's part and the rest.

uv run --no-project -p 3.15+gil --with-requirements bench.py kernel_time.py
"""

import resource
import statistics

import bench

REPEAT = 10  # The kernel counts in coarse steps, so one round would be too short.


class Times(tuple):
    """Seconds outside and inside the kernel. bench.py only subtracts one from another."""

    def __sub__(self, other: "Times") -> "Times":
        return Times(a - b for a, b in zip(self, other, strict=True))


class Clock:
    @staticmethod
    def process_time() -> Times:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return Times((usage.ru_utime, usage.ru_stime))


def main() -> None:
    bench.time = Clock  # ty: ignore[invalid-assignment]
    for scenario in ("10,000 echoes, Protocol", "10,000 echoes, streams"):
        times: dict[str, list] = {loop: [] for loop in bench.LOOPS}
        for _ in range(7):
            for loop, results in times.items():
                results.append(bench.cpu_time(scenario, loop, REPEAT))
        for loop, results in times.items():
            outside, inside = (
                statistics.median(part) / REPEAT * 1e3 for part in zip(*results, strict=True)
            )
            print(f"{scenario}, {loop}: {inside:.0f} ms in the kernel, {outside:.0f} ms outside")


if __name__ == "__main__":
    main()

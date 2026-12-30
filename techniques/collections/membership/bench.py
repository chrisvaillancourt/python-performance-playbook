"""Test 1,000 values against collections of different sizes. Half of the values are present."""

from collections.abc import Callable, Container


def make_variants(size: int) -> dict[str, Callable[[], int]]:
    items = [f"item{i}" for i in range(size)]
    wanted = [items[i % size] if i % 2 else f"other{i}" for i in range(1000)]

    def count(known: Container[str]) -> Callable[[], int]:
        def run() -> int:
            found = 0
            for value in wanted:
                if value in known:
                    found += 1
            return found

        return run

    def build_then_count() -> int:
        return count(set(items))()

    return {
        "list": count(items),
        "set": count(set(items)),
        "set(items), built on each run": build_then_count,
    }


CASES = {
    "2 items": make_variants(2),
    "10 items": make_variants(10),
    "100 items": make_variants(100),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

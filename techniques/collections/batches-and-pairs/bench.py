"""Walk 10,000 numbers in tens, and in overlapping pairs."""

from itertools import batched, pairwise

NUMBERS = [i * 7919 % 10_007 for i in range(10_000)]


def slices() -> int:
    total = 0
    for start in range(0, len(NUMBERS), 10):
        total += len(NUMBERS[start : start + 10])
    return total


def with_batched() -> int:
    total = 0
    for batch in batched(NUMBERS, 10, strict=False):
        total += len(batch)
    return total


def by_index() -> list[int]:
    return [NUMBERS[i + 1] - NUMBERS[i] for i in range(len(NUMBERS) - 1)]


def with_zip() -> list[int]:
    return [after - before for before, after in zip(NUMBERS, NUMBERS[1:], strict=False)]


def with_pairwise() -> list[int]:
    return [after - before for before, after in pairwise(NUMBERS)]


CASES = {
    "batches of 10": {"xs[i : i + 10]": slices, "batched(xs, 10)": with_batched},
    "neighboring pairs": {
        "xs[i + 1] - xs[i]": by_index,
        "zip(xs, xs[1:])": with_zip,
        "pairwise(xs)": with_pairwise,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

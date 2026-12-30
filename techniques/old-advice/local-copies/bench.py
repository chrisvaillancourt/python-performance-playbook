"""Read a module global 1,000 times in a loop, directly or through a local copy."""

ITEMS = range(1000)
SCALE = 3


def read_global() -> int:
    total = 0
    for item in ITEMS:
        total += item * SCALE
    return total


def copy_to_local() -> int:
    scale = SCALE
    total = 0
    for item in ITEMS:
        total += item * scale
    return total


VARIANTS = {
    "global": read_global,
    "local copy": copy_to_local,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

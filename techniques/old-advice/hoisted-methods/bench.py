"""Append 1,000 items, looking the method up each time or once before the loop."""

ITEMS = range(1000)


def look_up_each_time() -> list[int]:
    out = []
    for item in ITEMS:
        out.append(item * 2)
    return out


def hoist() -> list[int]:
    out = []
    append = out.append
    for item in ITEMS:
        append(item * 2)
    return out


VARIANTS = {
    "out.append(x)": look_up_each_time,
    "append = out.append": hoist,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

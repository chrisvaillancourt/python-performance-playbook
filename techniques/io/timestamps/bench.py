"""Parse and write 1,000 ISO 8601 timestamps."""

from datetime import datetime, timedelta

MOMENTS = [datetime(2026, 12, 30, 12, 0, 0) + timedelta(seconds=i) for i in range(1000)]
TEXTS = [moment.isoformat() for moment in MOMENTS]


def strptime() -> list[datetime]:
    return [datetime.strptime(text, "%Y-%m-%dT%H:%M:%S") for text in TEXTS]


def fromisoformat() -> list[datetime]:
    return [datetime.fromisoformat(text) for text in TEXTS]


def strftime() -> list[str]:
    return [moment.strftime("%Y-%m-%dT%H:%M:%S") for moment in MOMENTS]


def isoformat() -> list[str]:
    return [moment.isoformat() for moment in MOMENTS]


CASES = {
    "parse": {
        "datetime.strptime(text, format)": strptime,
        "datetime.fromisoformat(text)": fromisoformat,
    },
    "write": {"moment.strftime(format)": strftime, "moment.isoformat()": isoformat},
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

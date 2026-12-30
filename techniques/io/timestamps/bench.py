"""Parse and write 1,000 ISO 8601 timestamps, and count them by the hour."""

from collections import Counter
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


SPREAD = [datetime(2026, 12, 30) + timedelta(seconds=i * 86) for i in range(1000)]
SPREAD_TEXTS = [moment.isoformat() for moment in SPREAD]


def format_then_count() -> dict[str, int]:
    return dict(Counter([moment.strftime("%Y-%m-%d %H:00") for moment in SPREAD]))


def isoformat_then_count() -> dict[str, int]:
    hours = Counter([moment.isoformat(" ", "hours") for moment in SPREAD])
    return {f"{hour}:00": count for hour, count in hours.items()}


def count_text() -> dict[str, int]:
    """If the times are still text in one time zone, there is no need to parse them."""
    hours = Counter([text[:13] for text in SPREAD_TEXTS])
    return {f"{hour.replace('T', ' ')}:00": count for hour, count in hours.items()}


def count_then_format() -> dict[str, int]:
    hours = Counter([(moment.date(), moment.hour) for moment in SPREAD])
    return {f"{day} {hour:02}:00": count for (day, hour), count in hours.items()}


CASES = {
    "parse": {
        "datetime.strptime(text, format)": strptime,
        "datetime.fromisoformat(text)": fromisoformat,
    },
    "write": {"moment.strftime(format)": strftime, "moment.isoformat()": isoformat},
    "count by hour": {
        "strftime for each, then count": format_then_count,
        "count (date, hour), then format": count_then_format,
        'count isoformat(" ", "hours")': isoformat_then_count,
        "count text[:13], without parsing": count_text,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

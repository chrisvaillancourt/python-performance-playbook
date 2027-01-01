"""Parse and write 1,000 timestamps, and count them by the hour."""

from collections import Counter
from datetime import datetime, timedelta

MOMENTS = [datetime(2026, 12, 30, 12, 0, 0) + timedelta(seconds=i) for i in range(1000)]
TEXTS = [moment.isoformat() for moment in MOMENTS]
MONTHS: dict[str, str] = dict(
    zip(
        "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
        "01 02 03 04 05 06 07 08 09 10 11 12".split(),
        strict=True,
    )
)
MONTH_NUMBERS: dict[str, int] = {name: int(number) for name, number in MONTHS.items()}
LOG_TEXTS = [f"30/Dec/2026:{moment:%H:%M:%S}" for moment in MOMENTS]
PRECISE = [moment + timedelta(microseconds=123_456) for moment in MOMENTS]


def strptime() -> list[datetime]:
    return [datetime.strptime(text, "%Y-%m-%dT%H:%M:%S") for text in TEXTS]


def fromisoformat() -> list[datetime]:
    return [datetime.fromisoformat(text) for text in TEXTS]


def strptime_log() -> list[datetime]:
    return [datetime.strptime(text, "%d/%b/%Y:%H:%M:%S") for text in LOG_TEXTS]


def rearrange_log() -> list[datetime]:
    return [
        datetime.fromisoformat(f"{text[7:11]}-{MONTHS[text[3:6]]}-{text[:2]}T{text[12:]}")
        for text in LOG_TEXTS
    ]


def slice_log() -> list[datetime]:
    return [
        datetime(
            int(text[7:11]),
            MONTH_NUMBERS[text[3:6]],
            int(text[:2]),
            int(text[12:14]),
            int(text[15:17]),
            int(text[18:20]),
        )
        for text in LOG_TEXTS
    ]


def strftime() -> list[str]:
    return [moment.strftime("%Y-%m-%dT%H:%M:%S") for moment in PRECISE]


def isoformat() -> list[str]:
    return [moment.isoformat(timespec="seconds") for moment in PRECISE]


SPREAD = [datetime(2026, 12, 30) + timedelta(seconds=i * 86) for i in range(1000)]
SPREAD_TEXTS = [moment.isoformat() for moment in SPREAD]


def format_then_count() -> dict[str, int]:
    return dict(Counter([moment.strftime("%Y-%m-%d %H:00") for moment in SPREAD]))


def count_text() -> dict[str, int]:
    """If the times are still text in one time zone, there is no need to parse them."""
    hours = Counter([text[:13] for text in SPREAD_TEXTS])
    return {f"{hour.replace('T', ' ')}:00": count for hour, count in hours.items()}


def count_then_format() -> dict[str, int]:
    hours = Counter([(moment.date(), moment.hour) for moment in SPREAD])
    return {f"{day} {hour:02}:00": count for (day, hour), count in hours.items()}


CASES = {
    "parse 2026-12-30T12:00:00": {
        "datetime.strptime(text, format)": strptime,
        "datetime.fromisoformat(text)": fromisoformat,
    },
    "parse 30/Dec/2026:12:00:00": {
        "datetime.strptime(text, format)": strptime_log,
        "rearrange for datetime.fromisoformat": rearrange_log,
        "slices and int() for datetime()": slice_log,
    },
    "write": {
        "moment.strftime(format)": strftime,
        'moment.isoformat(timespec="seconds")': isoformat,
    },
    "count by hour": {
        "strftime for each, then count": format_then_count,
        "count (date, hour), then format": count_then_format,
        "count text[:13], without parsing": count_text,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

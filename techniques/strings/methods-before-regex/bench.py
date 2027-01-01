"""Test and split 1,000 log lines with string methods and with regular expressions."""

import random
import re
from collections.abc import Callable

RANDOM = random.Random(1)


def make_line(i: int) -> str:
    """Return a log line, or in one of ten cases a line of a traceback without date and status."""
    if i % 10 == 9:
        return f'  File "/srv/app/views/{RANDOM.choice(["items", "users"])}.py", line {i}, in get'
    path = RANDOM.choice(["/api/items", "/api/users", "/static/app.js", "/login"])
    status = RANDOM.choice([200, 200, 200, 304, 404, 500])
    return f"2026-12-30T12:{i % 60:02}:07Z INFO request path={path}/{i} status={status} took={i}ms"


LINES = [make_line(i) for i in range(1000)]
TEXT = "\n".join(LINES)
IS_ERROR = re.compile(r"status=500")
HAS_DATE = re.compile(r"2026-")
STATUS = re.compile(r"status=(\d+)")


def contains_regex() -> int:
    return sum([IS_ERROR.search(line) is not None for line in LINES])


def contains_in() -> int:
    return sum(["status=500" in line for line in LINES])


def prefix_regex() -> int:
    return sum([HAS_DATE.prefixmatch(line) is not None for line in LINES])


def prefix_method() -> int:
    return sum([line.startswith("2026-") for line in LINES])


def extract_uncompiled() -> list[str]:
    return [match[1] for line in LINES if (match := re.search(r"status=(\d+)", line))]


def extract_compiled() -> list[str]:
    return [match[1] for line in LINES if (match := STATUS.search(line))]


def extract_partition() -> list[str]:
    return [status for line in LINES if (status := line.partition("status=")[2].partition(" ")[0])]


def extract_whole_text() -> list[str]:
    return STATUS.findall(TEXT)


def find_in_long_text(word: str) -> dict[str, Callable[[], bool]]:
    """Look for a word that isn't there, so that the whole text is read."""
    pattern = re.compile(word)
    return {
        f'compile("{word}").search(text)': lambda: pattern.search(TEXT) is not None,
        f'"{word}" in text': lambda: word in TEXT,
    }


CASES = {
    "contains, 1,000 lines": {
        "pattern.search(line)": contains_regex,
        '"status=500" in line': contains_in,
    },
    "starts with": {
        "pattern.prefixmatch(line)": prefix_regex,
        'line.startswith("2026-")': prefix_method,
    },
    "extract a field": {
        "pattern.search(line)": extract_compiled,
        "re.search(text, line)": extract_uncompiled,
        "line.partition() twice": extract_partition,
        "pattern.findall(all_lines)": extract_whole_text,
    },
    "contains, one text of 73 KB": find_in_long_text("CRITICAL"),
    "the same, another word": find_in_long_text("status=503"),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Test and split 1,000 log lines with string methods and with regular expressions."""

import re

LINES = [
    f"2026-12-30T12:00:00Z INFO request path=/api/items/{i} status=200 took=12ms"
    for i in range(1000)
]
TEXT = "\n".join(LINES)
HAS_STATUS = re.compile(r"status=")
STARTS_WITH_YEAR = re.compile(r"2026-")
STATUS = re.compile(r"status=(\d+)")


def contains_regex() -> int:
    return sum([HAS_STATUS.search(line) is not None for line in LINES])


def contains_in() -> int:
    return sum(["status=" in line for line in LINES])


def prefix_regex() -> int:
    return sum([STARTS_WITH_YEAR.prefixmatch(line) is not None for line in LINES])


def prefix_method() -> int:
    return sum([line.startswith("2026-") for line in LINES])


def extract_uncompiled() -> list[str]:
    found = []
    for line in LINES:
        if match := re.search(r"status=(\d+)", line):
            found.append(match[1])
    return found


def extract_compiled() -> list[str]:
    found = []
    for line in LINES:
        if match := STATUS.search(line):
            found.append(match[1])
    return found


def extract_partition() -> list[str]:
    return [line.partition("status=")[2].partition(" ")[0] for line in LINES]


def extract_whole_text() -> list[str]:
    return STATUS.findall(TEXT)


CASES = {
    "contains": {"pattern.search(line)": contains_regex, '"status=" in line': contains_in},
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
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

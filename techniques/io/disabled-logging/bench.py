"""Call logger.debug() for 1,000 different values while the logger's level is INFO."""

import json
import logging
from collections.abc import Callable, Sequence

logger = logging.getLogger("bench")
logger.setLevel(logging.INFO)

IDS = range(100_000, 101_000)
NAMES = [f"user{i}" for i in IDS]
RECORDS = [{"id": i, "name": f"user{i}", "tags": ["a", "b"], "score": i * 0.37} for i in IDS]


def f_string(values: Sequence[object]) -> None:
    for value in values:
        logger.debug(f"saved {value}")


def argument(values: Sequence[object]) -> None:
    for value in values:
        logger.debug("saved %s", value)


def costly_argument(values: Sequence[object]) -> None:
    for value in values:
        logger.debug("saved %s", json.dumps(value))


def guarded(values: Sequence[object]) -> None:
    for value in values:
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("saved %s", json.dumps(value))


def compare(values: Sequence[object]) -> dict[str, Callable[[], None]]:
    return {
        'logger.debug(f"saved {value}")': lambda: f_string(values),
        'logger.debug("saved %s", value)': lambda: argument(values),
        "if logger.isEnabledFor(DEBUG): ...": lambda: guarded(values),
    }


CASES = {
    "a small dict": compare(RECORDS)
    | {'logger.debug("saved %s", json.dumps(value))': lambda: costly_argument(RECORDS)},
    "an integer": compare(IDS),
    "a short string": compare(NAMES),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

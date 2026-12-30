"""Call logger.debug() 1,000 times while the logger's level is INFO."""

import json
import logging

logger = logging.getLogger("bench")
logger.setLevel(logging.INFO)
RECORD = {"id": 1, "name": "user1", "tags": ["a", "b"], "score": 0.5}


def f_string() -> None:
    for _ in range(1000):
        logger.debug(f"saved {RECORD}")


def arguments() -> None:
    for _ in range(1000):
        logger.debug("saved %s", RECORD)


def costly_argument() -> None:
    for _ in range(1000):
        logger.debug("saved %s", json.dumps(RECORD))


def guarded() -> None:
    for _ in range(1000):
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("saved %s", json.dumps(RECORD))


VARIANTS = {
    'logger.debug(f"saved {record}")': f_string,
    'logger.debug("saved %s", record)': arguments,
    'logger.debug("saved %s", json.dumps(record))': costly_argument,
    "if logger.isEnabledFor(DEBUG): ...": guarded,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

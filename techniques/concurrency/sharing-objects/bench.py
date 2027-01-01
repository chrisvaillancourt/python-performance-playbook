"""Do 200,000 steps in one thread, or in four that use the same objects or their own."""

import copy
import json
import sys
import threading
from collections.abc import Callable
from functools import partial

THREADS = 4
STEPS = 200_000
NAMES = [f"customer {i}" for i in range(10)]


def make_names() -> list[str]:
    """Build strings that are equal to NAMES but other objects, like the ones read from a file."""
    return [f"customer {i}" for i in range(10)]


def run(work: Callable[[int], None], threads: int) -> int:
    """Split the steps over the threads. One thread is this one."""
    if threads == 1:
        work(STEPS)
        return STEPS
    workers = [threading.Thread(target=work, args=(STEPS // threads,)) for _ in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return STEPS


# Call a function that is stored in a container


def start(value: int) -> int:
    return value


def stop(value: int) -> int:
    return value


HANDLERS = {"start": start, "stop": stop}
HANDLER_TUPLE = (start, stop)
COMMANDS = ["start", "stop"] * 50


def call_from_dict(steps: int) -> None:
    for i in range(steps // len(COMMANDS)):
        for command in COMMANDS:
            HANDLERS[command](i)


def call_from_tuple(steps: int) -> None:
    """For this, the commands have to be numbers, such as the codes of a protocol."""
    codes = [("start", "stop").index(command) for command in COMMANDS]
    for i in range(steps // len(codes)):
        for code in codes:
            HANDLER_TUPLE[code](i)


def call_by_name(steps: int) -> None:
    for i in range(steps // len(COMMANDS)):
        for command in COMMANDS:
            if command == "start":
                start(i)
            else:
                stop(i)


# Look up strings that were made at run time

DICT = {name: 1 for name in NAMES}
INTERNED_DICT = {sys.intern(name): 1 for name in make_names()}
SET = set(make_names())
FROZENSET = frozenset(make_names())


def look_up(prices: dict[str, int], steps: int) -> None:
    names = make_names()
    for _ in range(steps // 10):
        for name in names:
            prices[name]


def test_membership(known: set[str] | frozenset[str], steps: int) -> None:
    names = make_names()
    for _ in range(steps // 10):
        for name in names:
            name in known  # noqa: B015


# Look up floats that were made at run time

DOCUMENT = json.dumps({name: i + 0.5 for i, name in enumerate(NAMES)})
RATES = json.loads(DOCUMENT)


def read_rates(get_rates: Callable[[], dict[str, float]], steps: int) -> None:
    rates, names = get_rates(), make_names()
    for _ in range(steps // 10):
        for name in names:
            rates[name]


# Use a global number

RATE = float("0.19")


def global_float(steps: int) -> None:
    total = 0.0
    for _ in range(steps):
        total += RATE


def local_float(steps: int) -> None:
    rate, total = RATE, 0.0
    for _ in range(steps):
        total += rate


CASES = {
    "add a global float": {
        "1 thread": lambda: run(global_float, 1),
        "4 threads": lambda: run(global_float, THREADS),
        "4 threads, copied to a local first": lambda: run(local_float, THREADS),
    },
    "read floats from a dict": {
        "1 thread": lambda: run(partial(read_rates, lambda: RATES), 1),
        "4 threads, the same dict": lambda: run(partial(read_rates, lambda: RATES), THREADS),
        "4 threads, a copy of the dict in each": lambda: run(
            partial(read_rates, lambda: copy.deepcopy(RATES)), THREADS
        ),
        "4 threads, json.loads in each": lambda: run(
            partial(read_rates, lambda: json.loads(DOCUMENT)), THREADS
        ),
    },
    "look up a name in a dict": {
        "1 thread": lambda: run(partial(look_up, DICT), 1),
        "4 threads": lambda: run(partial(look_up, DICT), THREADS),
        "4 threads, keys interned": lambda: run(partial(look_up, INTERNED_DICT), THREADS),
    },
    "find a name in a set": {
        "4 threads, set": lambda: run(partial(test_membership, SET), THREADS),
        "4 threads, frozenset": lambda: run(partial(test_membership, FROZENSET), THREADS),
    },
    "call a handler": {
        "1 thread, HANDLERS[name](x)": lambda: run(call_from_dict, 1),
        "4 threads, HANDLERS[name](x)": lambda: run(call_from_dict, THREADS),
        "4 threads, a tuple of functions": lambda: run(call_from_tuple, THREADS),
        "4 threads, if name == ...": lambda: run(call_by_name, THREADS),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

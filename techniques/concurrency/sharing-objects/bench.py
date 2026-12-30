"""Do 200,000 steps in one thread, or in four that use the same objects or their own."""

import ctypes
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


# Take objects out of a list


class Point:
    def __init__(self) -> None:
        self.x = 1


def read_ten(items: list, steps: int) -> None:
    for _ in range(steps // 10):
        for item in items:
            item  # noqa: B018


def read_from_list(make: Callable[[], list]) -> dict[str, Callable[[], int]]:
    shared = make() * 10  # Longer, because each start of a loop takes a reference to the list.
    return {
        "1 thread": lambda: run(partial(read_ten, shared), 1),
        "4 threads, the same objects": lambda: run(partial(read_ten, shared), THREADS),
        "4 threads, each makes its own": lambda: run(
            lambda steps: read_ten(make() * 10, steps), THREADS
        ),
    }


def make_immortal(points: list[Point]) -> list[Point]:
    """Tell CPython not to count references to these objects, and never to free them."""
    set_immortal = ctypes.pythonapi.PyUnstable_SetImmortal
    set_immortal.argtypes = [ctypes.c_void_p]
    for i in range(len(points)):
        worked = set_immortal(id(points[i]))  # Only while nothing but the list refers to it.
        assert worked
    return points


IMMORTAL_POINTS = make_immortal([Point() for _ in range(10)]) * 10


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
INTERNED_SET = set(INTERNED_DICT)
FROZENSET = frozenset(make_names())
DOCUMENT = '{"limit": 5, "debug": false}'
SETTINGS = json.loads(DOCUMENT)
INTERNED_SETTINGS = {sys.intern(key): value for key, value in SETTINGS.items()}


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


def read_setting(settings: dict[str, int], steps: int) -> None:
    for _ in range(steps):
        settings["limit"]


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


# Who made the objects

POINTS = [Point() for _ in range(1000)]


def made_by_another_thread() -> list[Point]:
    made: list[Point] = []
    maker = threading.Thread(target=lambda: made.extend([Point() for _ in range(1000)]))
    maker.start()
    maker.join()
    return made


FROM_ELSEWHERE = made_by_another_thread()


def add_up(points: list[Point], steps: int) -> None:
    total = 0
    for _ in range(steps // len(points)):
        for point in points:
            total += point.x


def a_quarter_each() -> int:
    parts = iter([FROM_ELSEWHERE[start : start + 250] for start in range(0, 1000, 250)])
    parts = threading.serialize_iterator(parts)
    return run(lambda steps: add_up(next(parts), steps), THREADS)


CASES = {
    "read floats from a list": read_from_list(lambda: [float(f"{i}.5") for i in range(10)]),
    "read strings from a list": read_from_list(make_names),
    "read instances from a list": {
        **read_from_list(lambda: [Point() for _ in range(10)]),
        "4 threads, PyUnstable_SetImmortal": lambda: run(
            partial(read_ten, IMMORTAL_POINTS), THREADS
        ),
    },
    "call a handler": {
        "1 thread, HANDLERS[name](x)": lambda: run(call_from_dict, 1),
        "4 threads, HANDLERS[name](x)": lambda: run(call_from_dict, THREADS),
        "1 thread, a tuple of functions": lambda: run(call_from_tuple, 1),
        "4 threads, a tuple of functions": lambda: run(call_from_tuple, THREADS),
        "1 thread, if name == ...": lambda: run(call_by_name, 1),
        "4 threads, if name == ...": lambda: run(call_by_name, THREADS),
    },
    "look up a name in a dict": {
        "1 thread": lambda: run(partial(look_up, DICT), 1),
        "4 threads": lambda: run(partial(look_up, DICT), THREADS),
        "1 thread, keys interned": lambda: run(partial(look_up, INTERNED_DICT), 1),
        "4 threads, keys interned": lambda: run(partial(look_up, INTERNED_DICT), THREADS),
    },
    "find a name in a set": {
        "1 thread": lambda: run(partial(test_membership, SET), 1),
        "4 threads": lambda: run(partial(test_membership, SET), THREADS),
        "4 threads, names interned": lambda: run(partial(test_membership, INTERNED_SET), THREADS),
        "1 thread, frozenset": lambda: run(partial(test_membership, FROZENSET), 1),
        "4 threads, frozenset": lambda: run(partial(test_membership, FROZENSET), THREADS),
    },
    "settings from json.loads": {
        '1 thread, SETTINGS["limit"]': lambda: run(partial(read_setting, SETTINGS), 1),
        '4 threads, SETTINGS["limit"]': lambda: run(partial(read_setting, SETTINGS), THREADS),
        "4 threads, keys interned": lambda: run(partial(read_setting, INTERNED_SETTINGS), THREADS),
    },
    "add a global float": {
        "1 thread": lambda: run(global_float, 1),
        "4 threads": lambda: run(global_float, THREADS),
        "4 threads, copied to a local first": lambda: run(local_float, THREADS),
    },
    "add up 1,000 instances": {
        "1 thread, which made them": lambda: run(partial(add_up, POINTS), 1),
        "1 thread, made by another": lambda: run(partial(add_up, FROM_ELSEWHERE), 1),
        "4 threads, a quarter each": a_quarter_each,
        "4 threads, all of them": lambda: run(partial(add_up, POINTS), THREADS),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Use enum members and plain constants 1,000 times."""

import json
from collections.abc import Callable
from enum import Enum, Flag, IntFlag, StrEnum

STEPS = range(1000)


class Status(Enum):
    NEW = "new"
    PAID = "paid"
    SENT = "sent"


class StatusText(StrEnum):
    NEW = "new"
    PAID = "paid"
    SENT = "sent"


class Access(Flag):
    READ = 1
    WRITE = 2
    DELETE = 4


class IntAccess(IntFlag):
    READ = 1
    WRITE = 2
    DELETE = 4


NEW, PAID = "new", "paid"
READ, WRITE = 1, 2
# Strings from a file are other objects than the constants, so they have to be compared. Python
# remembers their hash after the first use. Those that are split from LINE have none yet.
TEXTS: list[str] = json.loads(json.dumps(["new", "paid", "sent", "paid"] * 250))
LINE = ",".join(TEXTS)
MEMBERS = [Status(text) for text in TEXTS]
BY_VALUE = {status.value: status for status in Status}
READ_WRITE = Access.READ | Access.WRITE
BOTH = READ | WRITE


def compare_members() -> int:
    paid = 0
    for status in MEMBERS:
        if status is Status.PAID:
            paid += 1
    return paid


def compare_constants() -> int:
    paid = 0
    for status in TEXTS:
        if status == PAID:
            paid += 1
    return paid


def compare_with_str_enum() -> int:
    paid = 0
    for status in TEXTS:
        if status == StatusText.PAID:
            paid += 1
    return paid


def compare_values() -> int:
    paid = 0
    for status in MEMBERS:
        if status.value == "paid":
            paid += 1
    return paid


def loop(expression: str) -> Callable[[], bool]:
    """Evaluate an expression with flags 1,000 times, without a function call for each."""
    names = {
        "READ": READ,
        "WRITE": WRITE,
        "BOTH": BOTH,
        "Access": Access,
        "IntAccess": IntAccess,
        "READ_WRITE": READ_WRITE,
        "STEPS": STEPS,
    }
    source = f"def run():\n    for _ in STEPS:\n        result = {expression}\n"
    exec(source + "    return bool(result)\n", names)
    return names["run"]  # ty: ignore[invalid-explicit-return]


CASES = {
    "is this order paid?": {
        "text == PAID": compare_constants,
        "text == StatusText.PAID, a StrEnum": compare_with_str_enum,
        "status is Status.PAID": compare_members,
        "status.value == 'paid'": compare_values,
    },
    "text to member": {
        "Status(text)": lambda: [Status(text) for text in TEXTS].count(Status.PAID),
        "BY_VALUE[text], a dict": lambda: [BY_VALUE[text] for text in TEXTS].count(Status.PAID),
    },
    "split a line, text to member": {
        "Status(text)": lambda: [Status(text) for text in LINE.split(",")].count(Status.PAID),
        "BY_VALUE[text], a dict": lambda: [BY_VALUE[text] for text in LINE.split(",")].count(
            Status.PAID
        ),
    },
    "member to text": {
        "status.value": lambda: [status.value for status in MEMBERS] == TEXTS,
        "status._value_": lambda: [status._value_ for status in MEMBERS] == TEXTS,
    },
    "test a flag": {
        "BOTH & WRITE, integers": loop("BOTH & WRITE"),
        "READ_WRITE & Access.WRITE": loop("READ_WRITE & Access.WRITE"),
        "Access.WRITE in READ_WRITE": loop("Access.WRITE in READ_WRITE"),
    },
    "combine two flags and test one": {
        "integers": loop("(READ | WRITE) & WRITE"),
        "Flag": loop("(Access.READ | Access.WRITE) & Access.WRITE"),
        "IntFlag": loop("(IntAccess.READ | IntAccess.WRITE) & IntAccess.WRITE"),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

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
# Strings from a file are other objects than the constants, so they have to be compared.
TEXTS: list[str] = json.loads(json.dumps(["new", "paid", "sent", "paid"] * 250))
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


def flags(both: Callable[[], object]) -> Callable[[], bool]:
    def run() -> bool:
        result: object = False
        for _ in STEPS:
            result = both()
        return bool(result)

    return run


CASES = {
    "is this order paid?": {
        "text == PAID": compare_constants,
        "text == StatusText.PAID, a StrEnum": compare_with_str_enum,
        "status is Status.PAID": compare_members,
        "status.value == 'paid'": compare_values,
    },
    "text to member": {
        "Status(text)": lambda: [Status(text) for text in TEXTS].count(Status.PAID),
        "Status[name]": lambda: [Status[name] for name in NAMES].count(Status.PAID),
        "BY_VALUE[text], a dict": lambda: [BY_VALUE[text] for text in TEXTS].count(Status.PAID),
    },
    "member to text": {
        "status.value": lambda: [status.value for status in MEMBERS] == TEXTS,
        "status._value_": lambda: [status._value_ for status in MEMBERS] == TEXTS,
    },
    "test a flag": {
        "BOTH & WRITE, integers": flags(lambda: BOTH & WRITE),
        "READ_WRITE & Access.WRITE": flags(lambda: READ_WRITE & Access.WRITE),
        "Access.WRITE in READ_WRITE": flags(lambda: Access.WRITE in READ_WRITE),
    },
    "combine two flags and test one": {
        "READ | WRITE, integers": flags(lambda: (READ | WRITE) & WRITE),
        "Access.READ | Access.WRITE": flags(lambda: (Access.READ | Access.WRITE) & Access.WRITE),
        "IntFlag": flags(lambda: (IntAccess.READ | IntAccess.WRITE) & IntAccess.WRITE),
    },
}
NAMES = [text.upper() for text in TEXTS]

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

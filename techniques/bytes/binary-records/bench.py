# /// script
# dependencies = ["numpy>=2.6"]
# ///
"""Decode fixed-size records, and numbers of one type."""

import struct
from array import array
from collections.abc import Callable

import numpy as np

RECORD = struct.Struct("<IHd")
LAYOUT = np.dtype([("number", "<u4"), ("flags", "<u2"), ("value", "<f8")])
# Halves, so that the sums are exact in whatever order they are added up.
RECORDS = b"".join([RECORD.pack(i * 7919, i % 5000, i * 0.5) for i in range(5000)])
FLOATS = struct.pack("=5000d", *[i * 0.5 for i in range(5000)])


def unpack_slices() -> list[tuple]:
    starts = range(0, len(RECORDS), RECORD.size)
    return [struct.unpack("<IHd", RECORDS[start : start + 14]) for start in starts]


def unpack_from() -> list[tuple]:
    starts = range(0, len(RECORDS), RECORD.size)
    return [RECORD.unpack_from(RECORDS, start) for start in starts]


def iter_unpack() -> list[tuple]:
    return list(RECORD.iter_unpack(RECORDS))


def floats_unpack() -> float:
    return sum(struct.unpack("=5000d", FLOATS))


def floats_array() -> float:
    return sum(array("d", FLOATS))


def floats_view() -> float:
    return sum(memoryview(FLOATS).cast("d"))


def floats_numpy() -> float:
    return float(np.frombuffer(FLOATS).sum())


def add_up_a_field(count: int) -> dict[str, Callable[[], float]]:
    data = RECORDS[: count * RECORD.size]

    def loop() -> float:
        total = 0.0
        for _number, _flags, value in RECORD.iter_unpack(data):
            total += value
        return total

    return {
        "loop over RECORD.iter_unpack(data)": loop,
        'np.frombuffer(data, layout)["value"].sum()': lambda: float(
            np.frombuffer(data, LAYOUT)["value"].sum()
        ),
    }


CASES = {
    "5,000 records to tuples": {
        'struct.unpack("<IHd", data[a:b])': unpack_slices,
        "RECORD.unpack_from(data, start)": unpack_from,
        "RECORD.iter_unpack(data)": iter_unpack,
    },
    "add up a field, 10 records": add_up_a_field(10),
    "add up a field, 100 records": add_up_a_field(100),
    "add up a field, 5,000 records": add_up_a_field(5000),
    "add up 5,000 doubles": {
        'struct.unpack("=5000d", data)': floats_unpack,
        'array("d", data)': floats_array,
        'memoryview(data).cast("d")': floats_view,
        "np.frombuffer(data).sum()": floats_numpy,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

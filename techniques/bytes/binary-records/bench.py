"""Decode 5,000 fixed-size records, and 5,000 numbers of one type."""

import struct
from array import array

RECORD = struct.Struct("<IHd")
RECORDS = b"".join([RECORD.pack(i, i % 100, i * 0.5) for i in range(5000)])
FLOATS = struct.pack("=5000d", *[i * 0.5 for i in range(5000)])


def slice_and_convert() -> list[tuple]:
    out = []
    for start in range(0, len(RECORDS), RECORD.size):
        number = int.from_bytes(RECORDS[start : start + 4], "little")
        small = int.from_bytes(RECORDS[start + 4 : start + 6], "little")
        out.append((number, small, struct.unpack("<d", RECORDS[start + 6 : start + 14])[0]))
    return out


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


CASES = {
    "records of three fields": {
        "slice, then convert each field": slice_and_convert,
        "RECORD.unpack_from(data, start)": unpack_from,
        "RECORD.iter_unpack(data)": iter_unpack,
    },
    "add up 5,000 doubles": {
        'struct.unpack("=5000d", data)': floats_unpack,
        'array("d", data)': floats_array,
        'memoryview(data).cast("d")': floats_view,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Pickle and unpickle a record that holds a 16 MiB buffer, in one process."""

import pickle

BUFFER = bytearray(16 * 1024 * 1024)
RECORD = {"name": "tile", "shape": (4096, 4096)}


def in_band() -> int:
    data = pickle.dumps(RECORD | {"data": BUFFER}, protocol=5)
    return len(pickle.loads(data)["data"])


def out_of_band() -> int:
    buffers: list[pickle.PickleBuffer] = []
    record = RECORD | {"data": pickle.PickleBuffer(BUFFER)}
    data = pickle.dumps(record, protocol=5, buffer_callback=buffers.append)
    return len(memoryview(pickle.loads(data, buffers=buffers)["data"]))


VARIANTS = {
    "pickle.dumps(record)": in_band,
    "pickle.dumps(record, buffer_callback=...)": out_of_band,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)

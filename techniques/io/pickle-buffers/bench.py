"""Send a record with a 16 MiB buffer through a file and through a socket."""

import os
import pickle
import random
import socket
import struct
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

BUFFER = bytearray(random.Random(1).randbytes(16 * 1024 * 1024))
RECORD = {"name": "tile", "shape": (4096, 4096), "data": BUFFER}
SIZES = struct.Struct("QQ")
# A folder in memory, so that the speed of a disk doesn't matter.
FOLDER = tempfile.TemporaryDirectory(dir="/dev/shm" if os.path.isdir("/dev/shm") else None)
PATH = Path(FOLDER.name) / "record"


def check(record: dict[str, Any]) -> tuple[str, int, bytes]:
    data = memoryview(record["data"])
    return record["name"], len(data), bytes(data[-8:])


def take_out() -> tuple[bytes, memoryview]:
    """Pickle the record without its buffer, and return both."""
    buffers: list[pickle.PickleBuffer] = []
    record = RECORD | {"data": pickle.PickleBuffer(BUFFER)}
    data = pickle.dumps(record, protocol=5, buffer_callback=buffers.append)
    return data, buffers[0].raw()


def only_pickle() -> tuple[str, int, bytes]:
    return check(pickle.loads(pickle.dumps(RECORD, protocol=5)))


def only_pickle_out_of_band() -> tuple[str, int, bytes]:
    data, buffer = take_out()
    return check(pickle.loads(data, buffers=[buffer]))


def file_dumps() -> tuple[str, int, bytes]:
    with open(PATH, "wb") as file:
        file.write(pickle.dumps(RECORD, protocol=5))
    with open(PATH, "rb") as file:
        return check(pickle.loads(file.read()))


def file_dump() -> tuple[str, int, bytes]:
    with open(PATH, "wb") as file:
        pickle.dump(RECORD, file, protocol=5)
    with open(PATH, "rb") as file:
        return check(pickle.load(file))


def file_out_of_band() -> tuple[str, int, bytes]:
    data, buffer = take_out()
    with open(PATH, "wb") as file:
        file.write(SIZES.pack(len(data), len(buffer)))
        file.write(data)
        file.write(buffer)
    with open(PATH, "rb") as file:
        data_size, buffer_size = SIZES.unpack(file.read(SIZES.size))
        data, received = file.read(data_size), bytearray(buffer_size)
        file.readinto(received)
    return check(pickle.loads(data, buffers=[received]))


def receive(connection: socket.socket, size: int) -> bytearray:
    data = bytearray(size)
    rest = memoryview(data)
    while rest:
        rest = rest[connection.recv_into(rest) :]
    return data


def through_socket(
    send: Callable[[socket.socket], None], load: Callable[[socket.socket], dict[str, Any]]
) -> tuple[str, int, bytes]:
    """Send from a second thread, because the socket holds only a part of the data."""
    here, there = socket.socketpair()
    with here, there:
        sender = threading.Thread(target=send, args=(there,))
        sender.start()
        record = load(here)
        sender.join()
    return check(record)


def send_dumps(connection: socket.socket) -> None:
    data = pickle.dumps(RECORD, protocol=5)
    connection.sendall(SIZES.pack(len(data), 0))
    connection.sendall(data)


def load_dumps(connection: socket.socket) -> dict[str, Any]:
    size, _ = SIZES.unpack(receive(connection, SIZES.size))
    return pickle.loads(receive(connection, size))


def send_dump(connection: socket.socket) -> None:
    with connection.makefile("wb") as file:
        pickle.dump(RECORD, file, protocol=5)


def load_dump(connection: socket.socket) -> dict[str, Any]:
    with connection.makefile("rb") as file:
        return pickle.load(file)


def send_out_of_band(connection: socket.socket) -> None:
    data, buffer = take_out()
    connection.sendall(SIZES.pack(len(data), len(buffer)))
    connection.sendall(data)
    connection.sendall(buffer)


def load_out_of_band(connection: socket.socket) -> dict[str, Any]:
    data_size, buffer_size = SIZES.unpack(receive(connection, SIZES.size))
    data = receive(connection, data_size)
    return pickle.loads(data, buffers=[receive(connection, buffer_size)])


CASES: dict[str, dict[str, Callable[[], tuple[str, int, bytes]]]] = {
    "only pickle and unpickle": {
        "dumps(), loads()": only_pickle,
        "dumps(buffer_callback=), loads(buffers=)": only_pickle_out_of_band,
    },
    "through a file": {
        "dumps(), write, read, loads()": file_dumps,
        "dump(), load()": file_dump,
        "dumps(buffer_callback=), loads(buffers=)": file_out_of_band,
    },
    "through a socket": {
        "dumps(), send, receive, loads()": lambda: through_socket(send_dumps, load_dumps),
        "dump(), load() on makefile()": lambda: through_socket(send_dump, load_dump),
        "dumps(buffer_callback=), loads(buffers=)": lambda: through_socket(
            send_out_of_band, load_out_of_band
        ),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

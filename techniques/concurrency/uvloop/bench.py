# /// script
# dependencies = ["uvloop>=0.24"]
# ///
"""The CPU time that asyncio and uvloop need for tasks, and for a server with 200 connections.

clients.py creates the load in two other processes, so it doesn't count. They run on other CPUs.
"""

import asyncio
import json
import os
import sys
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

import uvloop

LOOPS = {"asyncio": asyncio.new_event_loop, "uvloop": uvloop.new_event_loop}
CLIENTS = Path(__file__).with_name("clients.py")
PROCESSES = 2
CONNECTIONS = 200
MESSAGES = 50  # For each connection.
SIZE = 100
TASKS = 10_000
RECORD = json.dumps({"id": 1, "tags": ["a", "b"], "items": [{"price": i} for i in range(20)]})


CPUS = sorted(os.sched_getaffinity(0))
SERVER_CPU, CLIENT_CPUS = {CPUS[0]}, set(CPUS[2:] or CPUS)


async def wait_once() -> None:
    await asyncio.sleep(0)


async def tasks(repeat: int) -> float:
    start = time.process_time()
    for _ in range(repeat):
        async with asyncio.TaskGroup() as group:
            for _ in range(TASKS):
                group.create_task(wait_once())
    return time.process_time() - start


async def timers(repeat: int) -> float:
    start = time.process_time()
    for _ in range(repeat):
        async with asyncio.TaskGroup() as group:
            for i in range(TASKS):
                group.create_task(asyncio.sleep(i % 10 / 1000))
    return time.process_time() - start


class Echo(asyncio.Protocol):
    def __init__(self, connected: Callable, closed: Callable) -> None:
        self.connected = connected
        self.closed = closed

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport
        self.connected(transport)

    def data_received(self, data: bytes) -> None:
        self.transport.write(data)  # ty: ignore[missing-attribute]

    def connection_lost(self, exc: Exception | None) -> None:
        self.closed()


def handle_request() -> bytes:
    """What a small handler does: parse, compute a little, write."""
    record = json.loads(RECORD)
    record["total"] = sum([item["price"] for item in record["items"]])
    return json.dumps(record).encode()


def serve(style: str) -> Callable[[int], Awaitable[float]]:
    async def run(repeat: int) -> float:
        transports: list = []
        left = CONNECTIONS
        ready, done = asyncio.Event(), asyncio.Event()

        def connected(transport) -> None:
            transports.append(transport)
            if len(transports) == CONNECTIONS:
                ready.set()

        def closed() -> None:
            nonlocal left
            left -= 1
            if not left:
                done.set()

        async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            connected(writer)
            while data := await reader.read(SIZE):
                if style == "with a handler":
                    handle_request()
                writer.write(data)
                await writer.drain()
            writer.close()
            closed()

        if style == "protocol":
            loop = asyncio.get_running_loop()
            server = await loop.create_server(lambda: Echo(connected, closed), "127.0.0.1", 0)
        else:
            server = await asyncio.start_server(handle, "127.0.0.1", 0, backlog=CONNECTIONS)
        port = server.sockets[0].getsockname()[1]
        arguments = [port, CONNECTIONS // PROCESSES, MESSAGES * repeat]
        os.sched_setaffinity(0, CLIENT_CPUS)  # The clients inherit this.
        clients = [
            await asyncio.create_subprocess_exec(sys.executable, CLIENTS, *map(str, arguments))
            for _ in range(PROCESSES)
        ]
        os.sched_setaffinity(0, SERVER_CPU)
        await ready.wait()
        start = time.process_time()
        for transport in transports:
            transport.write(b"!")
        await done.wait()
        used = time.process_time() - start
        for client in clients:
            assert await client.wait() == 0
        server.close()
        os.sched_setaffinity(0, CPUS)
        return used

    return run


SCENARIOS = {
    "10,000 tasks that yield once": tasks,
    "10,000 tasks that sleep up to 9 ms": timers,
    "10,000 echoes, Protocol": serve("protocol"),
    "10,000 echoes, streams": serve("streams"),
    "10,000 echoes, streams and a JSON handler": serve("with a handler"),
}


def cpu_time(scenario: str, loop: str, repeat: int) -> float:
    with asyncio.Runner(loop_factory=LOOPS[loop]) as runner:
        return runner.run(SCENARIOS[scenario](repeat))


CASES = {
    scenario: {
        loop: lambda scenario=scenario, loop=loop: cpu_time(scenario, loop, 1) > 0 for loop in LOOPS
    }
    for scenario in SCENARIOS
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for scenario in SCENARIOS:
        for loop in LOOPS:
            runner.bench_time_func(
                f"{scenario}: {loop}",
                lambda repeat, scenario=scenario, loop=loop: cpu_time(scenario, loop, repeat),
                metadata={"case": scenario, "variant": loop},
            )

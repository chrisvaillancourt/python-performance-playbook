"""Open connections to a server, wait for one byte on each, then play ping-pong until done.

    python clients.py PORT CONNECTIONS MESSAGES

It uses epoll and plain sockets, so that the load stays the same whichever event loop is measured.
It asks for news all the time and never sleeps, because waking a process costs the server time in a
virtual machine, and not always the same.
"""

import select
import socket
import sys
from dataclasses import dataclass

SIZE = 100


@dataclass(slots=True)
class Client:
    socket: socket.socket
    messages_left: int
    bytes_expected: int = 1  # One byte is the signal to start.


def main(port: int, connections: int, messages: int) -> None:
    poll = select.epoll()
    clients = {}
    for _ in range(connections):
        connection = socket.create_connection(("127.0.0.1", port))
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        clients[connection.fileno()] = Client(connection, messages)
        poll.register(connection, select.EPOLLIN)
    message = b"x" * SIZE
    while clients:
        for number, _ in poll.poll(0):
            client = clients[number]
            client.bytes_expected -= len(client.socket.recv(SIZE))
            if client.bytes_expected:
                continue
            if client.messages_left:
                client.messages_left -= 1
                client.bytes_expected = SIZE
                client.socket.sendall(message)
            else:
                poll.unregister(client.socket)
                client.socket.close()
                del clients[number]


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))

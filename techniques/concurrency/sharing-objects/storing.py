"""What four threads get done against one when they store a shared object.

Also prints which kinds of objects can't be made immortal.

uv run --no-project -p 3.15t storing.py
"""

import ctypes
import threading
import time
from collections.abc import Callable

STEPS = 2_000_000
THREADS = 4


def append_to_own_list(value: float) -> None:
    for _ in range(STEPS // 100):
        items = []
        for _ in range(100):
            items.append(value)


def calculate(value: float) -> None:
    total = 0.0
    for _ in range(STEPS):
        total += value


def seconds(work: Callable[[float], None], value: float, threads: int) -> float:
    workers = [threading.Thread(target=work, args=(value,)) for _ in range(threads)]
    start = time.perf_counter()
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return time.perf_counter() - start


def handler() -> None:
    pass


def main() -> None:
    for work in (append_to_own_list, calculate):
        for name, value in (("a float", float("2.5")), ("a small integer", 1)):
            alone = min([seconds(work, value, 1) for _ in range(3)])
            together = min([seconds(work, value, THREADS) for _ in range(3)])
            print(f"{work.__name__}, {name}: {alone * THREADS / together:.1f} times as much as one")

    set_immortal = ctypes.pythonapi.PyUnstable_SetImmortal
    set_immortal.argtypes = [ctypes.c_void_p]
    objects = {"a float": [float("2.5")], "a text": [" ".join("ab")], "a function": [handler]}
    for name, holder in objects.items():
        print(f"PyUnstable_SetImmortal, {name}: {bool(set_immortal(id(holder[0])))}")


if __name__ == "__main__":
    main()

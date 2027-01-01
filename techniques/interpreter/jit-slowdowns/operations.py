"""Time about fifty small operations with and without the JIT, each in a loop of its own.

    uv run --no-project -p 3.15+gil operations.py

This is the first test behind the note: it shows which operations are worth a real benchmark.
"""

import json
import os
import statistics
import subprocess
import sys
import time
from collections.abc import Callable

NUMBERS = "[i % 200 for i in range(2000)]"
TEXTS = "[f'k{i % 200}' for i in range(2000)]"
SETUP = """
import collections, re

class Error(Exception): pass

class Thing:
    def __init__(self, x): self.x = x
    @property
    def doubled(self): return self.x
    def method(self): return 1

class Child(Thing):
    def method(self): return super().method()

class A(Thing): pass
class B(Thing): pass
class C(Thing): pass

class Manager:
    def __enter__(self): return self
    def __exit__(self, *args): pass

def function(x): return x
def with_keyword(x, k): return x
def two(x, y): return x
def any_keywords(**kwargs): return kwargs
def generator(x):
    yield 1
    yield 2

manager, thing, child, things = Manager(), Thing(1), Child(1), [Thing(1), A(1), B(1), C(1)]
pair, five, small = [1, 2], [1, 2, 3, 4, 5], dict.fromkeys(range(5))
queue, by_tuple, pattern = collections.deque(range(5)), {(1, 2): 3}, re.compile("a")
d = {i: i for i in range(200)}
by_text = {f"k{i}": i for i in range(200)}
floats, lists = {i: 0.0 for i in range(200)}, {i: [] for i in range(200)}
known, items = set(range(200)), list(range(200))
"""
# Local names, as in most programs. The JIT makes d[x] faster when d is a global.
LOCALS = "things pair five small queue by_tuple pattern d by_text floats lists known items"
DEFAULTS = ", ".join([f"{name}={name}" for name in LOCALS.split()])
OPERATIONS = {
    "pass": "pass",
    "x in d": "x in d",
    "x in known (a set)": "x in known",
    "x in (1, 2, 3)": "x in (1, 2, 3)",
    "d[x]": "d[x]",
    "t += d[x]": "t += d[x]",
    "if d[x] == x + 1": "if d[x] == x + 1: t += 1",
    "d[x] = x": "d[x] = x",
    "floats[x] += 1.0": "floats[x] += 1.0",
    "lists[x].append(None)": "lists[x].append(None)",
    "by_tuple[1, 2]": "by_tuple[1, 2]",
    "d.get(x)": "d.get(x)",
    "items[x]": "items[x]",
    "t += items[x]": "t += items[x]",
    "items[1:3]": "items[1:3]",
    "len(items)": "len(items)",
    "function(x)": "function(x)",
    "with_keyword(x, k=1)": "with_keyword(x, k=1)",
    "two(*pair)": "two(*pair)",
    "any_keywords(a=x)": "any_keywords(a=x)",
    "Thing(x)": "Thing(x)",
    "thing.x = x": "thing.x = x",
    "thing.doubled, a property": "thing.doubled",
    "child.method(), with super()": "child.method()",
    "things[x % 4].x, four types": "things[x % 4].x",
    "isinstance(x, int)": "isinstance(x, int)",
    "isinstance(x, (str, int))": "isinstance(x, (str, int))",
    "try, no error": "try: t += x\n        except KeyError: pass",
    "raise and except": "try:\n            raise Error\n        except Error: pass",
    "with manager": "with manager: pass",
    "a, b = x, t": "a, b = x, t",
    "f-string": "f'{x}-a'",
    "for y in generator(x)": "for y in generator(x): pass",
    "any(... for y in ...)": "any(y for y in (0, 0))",
    "[y for y in five]": "[y for y in five]",
    "for k, v in small.items()": "for k, v in small.items(): pass",
    "for i, v in enumerate(five)": "for i, v in enumerate(five): pass",
    "for a, b in zip(five, five)": "for a, b in zip(five, five): pass",
    "queue.append(queue.popleft())": "queue.append(queue.popleft())",
    "x and t or x": "t = x and t or x",
    "0 <= x < 100": "0 <= x < 100",
    "x is None": "if x is None: t += 1",
    "pattern.match('abc')": "pattern.match('abc')",
}
TEXT_OPERATIONS = {
    "x in by_text": "x in by_text",
    "by_text[x]": "by_text[x]",
    "by_text[x] = x": "by_text[x] = x",
    "by_text.get(x)": "by_text.get(x)",
    "x == 'k5'": "if x == 'k5': t += 1",
    "x.startswith('k1')": "x.startswith('k1')",
    "x[0] of a text": "x[0]",
}


def nanoseconds(body: str, data: str) -> float:
    """Return the median time of one round of a loop, after a warm-up."""
    names: dict[str, Callable] = {}
    source = (
        f"{SETUP}\ndef run(data, {DEFAULTS}):\n"
        f"    t = 0\n    for x in data:\n        {body}\n    return t\n"
    )
    exec(f"{source}data = {data}\n", names)
    run, values, times = names["run"], names["data"], []
    end = time.perf_counter() + 0.15
    while time.perf_counter() < end:
        run(values)
    for _ in range(60):
        start = time.perf_counter()
        run(values)
        times.append(time.perf_counter() - start)
    return statistics.median(times) / 2000 * 1e9


def measure(jit: str) -> dict[str, float]:
    command = [sys.executable, __file__, "--measure"]
    environment = os.environ | {"PYTHON_JIT": jit}
    return json.loads(subprocess.run(command, env=environment, capture_output=True).stdout)


def main() -> None:
    default, jit = measure("0"), measure("1")
    print("| One round of the loop | default | default + JIT | |\n|---|---|---|---|")
    for name in sorted(default, key=lambda name: default[name] / jit[name]):
        ratio = default[name] / jit[name]
        verdict = f"{ratio:.2f}× faster" if ratio > 1 else f"{1 / ratio:.2f}× slower"
        print(f"| `{name}` | {default[name]:.1f} ns | {jit[name]:.1f} ns | {verdict} |")


if __name__ == "__main__":
    if "--measure" in sys.argv:
        groups = ((OPERATIONS, NUMBERS), (TEXT_OPERATIONS, TEXTS))
        print(
            json.dumps(
                {k: nanoseconds(body, data) for ops, data in groups for k, body in ops.items()}
            )
        )
    else:
        main()

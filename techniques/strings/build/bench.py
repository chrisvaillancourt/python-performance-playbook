"""Build one string from pieces that the loop makes, and from pieces that are ready."""

from collections.abc import Callable
from functools import partial


class Writer:
    def __init__(self) -> None:
        self.text = ""


def add_to_local(count: int) -> str:
    text = ""
    for i in range(count):
        text += f"row {i}\n"
    return text


def append_and_join(count: int) -> str:
    parts = []
    for i in range(count):
        parts.append(f"row {i}\n")
    return "".join(parts)


def join_comprehension(count: int) -> str:
    return "".join([f"row {i}\n" for i in range(count)])


def add_to_attribute(count: int) -> str:
    writer = Writer()
    for i in range(count):
        writer.text += f"row {i}\n"
    return writer.text


def add_to_shared_local(count: int) -> str:
    text = ""

    def result() -> str:
        return text

    for i in range(count):
        text += f"row {i}\n"
    return result()


def add_without_operator(count: int) -> str:
    text = ""
    for i in range(count):
        text = text + f"row {i}\n"
    return text


def add_two_parts(count: int) -> str:
    text = ""
    for i in range(count):
        text = text + f"row {i}" + "\n"
    return text


def add_ready(pieces: list[str]) -> str:
    text = ""
    for piece in pieces:
        text += piece
    return text


def make_variants(count: int) -> dict[str, Callable[[], str]]:
    return {
        'text += f"row {i}\\n"': partial(add_to_local, count),
        "parts.append(...), then join": partial(append_and_join, count),
        '"".join([... for i in ...])': partial(join_comprehension, count),
        "self.text += ...": partial(add_to_attribute, count),
        "text += ..., an inner function uses text": partial(add_to_shared_local, count),
        'text = text + f"row {i}\\n"': partial(add_without_operator, count),
        'text = text + f"row {i}" + "\\n"': partial(add_two_parts, count),
    }


PIECES = [f"row {i}\n" for i in range(1000)]
CASES = {
    "make 1,000 pieces": make_variants(1000),
    "make 10,000 pieces": make_variants(10_000),
    "1,000 ready pieces": {
        "text += piece": partial(add_ready, PIECES),
        '"".join(pieces)': partial("".join, PIECES),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

"""Build one string from 1,000 and from 10,000 pieces."""

from collections.abc import Callable
from functools import partial


class Writer:
    def __init__(self) -> None:
        self.text = ""


def add_to_local(pieces: list[str]) -> str:
    text = ""
    for piece in pieces:
        text += piece
    return text


def add_to_attribute(pieces: list[str]) -> str:
    writer = Writer()
    for piece in pieces:
        writer.text += piece
    return writer.text


def append_and_join(pieces: list[str]) -> str:
    parts = []
    for piece in pieces:
        parts.append(piece)
    return "".join(parts)


def join(pieces: list[str]) -> str:
    return "".join(pieces)


def make_variants(count: int) -> dict[str, Callable[[], str]]:
    pieces = [f"piece{i} " for i in range(count)]
    return {
        "text += piece": partial(add_to_local, pieces),
        "self.text += piece": partial(add_to_attribute, pieces),
        'parts.append(), "".join(parts)': partial(append_and_join, pieces),
        '"".join(pieces), already a list': partial(join, pieces),
    }


CASES = {"1,000 pieces": make_variants(1000), "10,000 pieces": make_variants(10_000)}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

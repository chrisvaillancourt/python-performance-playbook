"""Escape or delete characters in 1,500-character strings."""

import re
from collections.abc import Callable
from functools import partial

ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}
ESCAPE_TABLE = str.maketrans(ESCAPES)
SPECIAL = re.compile('[&<>"]')
DELETE_TABLE = str.maketrans("", "", "aeiou")
MANY = '<a href="x">Tom & Jerry</a> ' * 55
NONE = "nothing to escape in this one " * 50


def translate(text: str) -> str:
    return text.translate(ESCAPE_TABLE)


def chain(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;")
    return text.replace(">", "&gt;").replace('"', "&quot;")


def substitute(text: str) -> str:
    return SPECIAL.sub(lambda match: ESCAPES[match[0]], text)


def delete_translate() -> str:
    return NONE.translate(DELETE_TABLE)


def delete_chain() -> str:
    text = NONE
    for vowel in "aeiou":
        text = text.replace(vowel, "")
    return text


def delete_filter() -> str:
    return "".join([character for character in NONE if character not in "aeiou"])


def make_variants(text: str) -> dict[str, Callable[[], str]]:
    return {
        "text.translate(table)": partial(translate, text),
        "four chained .replace() calls": partial(chain, text),
        "pattern.sub(function, text)": partial(substitute, text),
    }


CASES = {
    "escape, many matches": make_variants(MANY),
    "escape, no matches": make_variants(NONE),
    "delete five vowels": {
        "text.translate(table)": delete_translate,
        "five .replace() calls": delete_chain,
        '"".join([c for c in text if ...])': delete_filter,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

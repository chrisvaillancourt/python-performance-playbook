# /// script
# dependencies = ["markupsafe>=3.0.4"]
# ///
"""Escape or delete characters in 1,500-character strings."""

import html
import re
from collections.abc import Callable
from functools import partial

import markupsafe

ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;"}
ESCAPE_TABLE = str.maketrans(ESCAPES)
SPECIAL = re.compile("[&<>\"']")
DELETE_TABLE = str.maketrans("", "", "aeiou")
# No quotes in the texts, because markupsafe writes them in another way.
PLAIN = "nothing to escape in this one " * 50
FRENCH = "voilà une journée d\u2019été à la plage " * 42


def substitute(text: str) -> str:
    return SPECIAL.sub(lambda match: ESCAPES[match[0]], text)


def delete_chain(text: str) -> str:
    for vowel in "aeiou":
        text = text.replace(vowel, "")
    return text


def escape(text: str) -> dict[str, Callable[[], str]]:
    return {
        "text.translate(table)": partial(text.translate, ESCAPE_TABLE),
        "html.escape(text), five .replace() calls": partial(html.escape, text),
        "markupsafe.escape(text)": partial(markupsafe.escape, text),
    }


def delete(text: str) -> dict[str, Callable[[], str]]:
    return {
        "text.translate(table)": partial(text.translate, DELETE_TABLE),
        "five .replace() calls": partial(delete_chain, text),
    }


MANY = "<b>Tom & Jerry</b> " * 79
CASES = {
    "escape, many matches": {
        **escape(MANY),
        "pattern.sub(function, text)": partial(substitute, MANY),
    },
    "escape, one match near the start": escape("Q&A: " + PLAIN),
    "escape, no match": escape(PLAIN),
    "escape, no match, French": escape(FRENCH),
    "delete five vowels": delete(PLAIN),
    "delete five vowels, French": delete(FRENCH),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

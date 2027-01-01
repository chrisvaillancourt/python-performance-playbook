# /// script
# dependencies = ["markupsafe>=3.0.4"]
# ///
"""Escape, delete or replace characters in 100 different pieces of Python's documentation.

The pieces are different because the processor learns the branches of a text that it sees again and
again. With a single text, markupsafe looked faster than html.escape, and it is slower.
"""

import html
import string
from collections.abc import Callable, Mapping
from functools import partial
from pydoc_data.topics import topics

import markupsafe

# No quotes in the texts, because markupsafe writes them in another way.
DOCS = "".join(topics.values()).encode("ascii", "ignore").decode()
DOCS = DOCS.translate(str.maketrans("", "", "\"'"))
PIECES = [DOCS[start : start + 1500] for start in range(0, 500_000, 5000)]
WITH_TAGS = [
    text.replace(" the ", " <b>the</b> & ").replace(" a ", " <i>a</i> ") for text in PIECES
]
PLAIN = [text.translate(str.maketrans("&<>", "+()")) for text in PIECES]
SHORT = [text[:30] for text in PIECES]
CURLY = [f"{text}\u2019" for text in PIECES]  # one character at the end isn't ASCII

ESCAPES = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;"}


def each(func: Callable[[str], str], texts: list[str]) -> list[str]:
    return [func(text) for text in texts]


def translate(table: Mapping[int, str | None], texts: list[str]) -> list[str]:
    return [text.translate(table) for text in texts]


def chain(old: str, new: str, texts: list[str]) -> list[str]:
    results = []
    for text in texts:
        for character in old:
            text = text.replace(character, new)
        results.append(text)
    return results


def escape(texts: list[str]) -> dict[str, Callable[[], list[str]]]:
    return {
        "html.escape(text), five .replace() calls": partial(each, html.escape, texts),
        "markupsafe.escape(text)": partial(each, markupsafe.escape, texts),
        "text.translate(table)": partial(translate, str.maketrans(ESCAPES), texts),
    }


def replace(texts: list[str], old: str, new: str) -> dict[str, Callable[[], list[str]]]:
    table = str.maketrans(dict.fromkeys(old, new or None))  # with "" it would be slow
    return {
        ".replace() for each character": partial(chain, old, new, texts),
        "text.translate(table)": partial(translate, table, texts),
    }


CASES = {
    "escape, few matches": escape(PIECES),
    "escape, many matches": escape(WITH_TAGS),
    "escape, no match": escape(PLAIN),
    "escape, 30 characters": escape(SHORT),
    "delete all punctuation": replace(PIECES, string.punctuation, ""),
    "delete all punctuation, not ASCII": replace(CURLY, string.punctuation, ""),
    "delete five vowels": replace(PIECES, "aeiou", ""),
    "tabs and line breaks to spaces": replace(PIECES, "\t\r\n", " "),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

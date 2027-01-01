"""Match and search with a nested quantifier that can backtrack, and with safer patterns."""

import re
from collections.abc import Callable

try:
    import re2
except ImportError:
    re2 = None

GIL_ONLY = ["google-re2>=1.1.20261208"]
NESTED = r"(?:\w+\s?)+:"
POSSESSIVE = r"(?:\w++\s?)++:"
SINGLE = r"\w[\w\s]*:"


def match_whole(text: str) -> dict[str, Callable[[], bool]]:
    slow, safe, simple = map(re.compile, (NESTED, POSSESSIVE, SINGLE))
    variants = {
        NESTED: lambda: slow.fullmatch(text) is not None,
        POSSESSIVE: lambda: safe.fullmatch(text) is not None,
        SINGLE: lambda: simple.fullmatch(text) is not None,
    }
    if re2:
        linear = re2.compile(NESTED)
        variants[f"re2: {NESTED}"] = lambda: linear.fullmatch(text) is not None
    return variants


def find_nothing(length: int) -> dict[str, Callable[[], bool]]:
    """Look for a colon after words, in a text of words without one."""
    text = ("some words without that sign " * (length // 29 + 1))[:length]
    safe = re.compile(POSSESSIVE)
    variants = {
        "safe.search(text)": lambda: safe.search(text) is not None,
        "safe.fullmatch(text)": lambda: safe.fullmatch(text) is not None,
    }
    if re2:
        linear = re2.compile(NESTED)
        variants["re2: slow.search(text)"] = lambda: linear.search(text) is not None
    return variants


CASES = {
    "matches": match_whole("a header name:"),
    "fails after 18 characters": match_whole("a" * 18 + "!"),
    "nothing to find in 1,000 characters": find_nothing(1000),
    "nothing to find in 10,000 characters": find_nothing(10_000),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

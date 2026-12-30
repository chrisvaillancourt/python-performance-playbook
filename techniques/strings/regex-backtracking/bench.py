"""Search text that doesn't match, with a nested quantifier that can backtrack."""

import re
from collections.abc import Callable

NESTED = re.compile(r"(?:\w+\s?)+:")
POSSESSIVE = re.compile(r"(?:\w++\s?)++:")
SINGLE = re.compile(r"\w[\w\s]*:")


def make_variants(text: str) -> dict[str, Callable[[], bool]]:
    return {
        r"(?:\w+\s?)+:": lambda: NESTED.fullmatch(text) is not None,
        r"(?:\w++\s?)++:": lambda: POSSESSIVE.fullmatch(text) is not None,
        r"\w[\w\s]*:": lambda: SINGLE.fullmatch(text) is not None,
    }


CASES = {
    "matches": make_variants("a header name:"),
    "fails after 18 characters": make_variants("a" * 18 + "!"),
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

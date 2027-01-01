"""Add up 1,000 order lines, price times quantity, as Decimal, as integer cents and as float."""

import json
import math
from decimal import Decimal

CENTS = [100 + i * 37 % 19_900 for i in range(1000)]
QUANTITIES = [1 + i % 4 for i in range(1000)]
FLOATS = [cents / 100 for cents in CENTS]
TEXTS = [f"{cents / 100:.2f}" for cents in CENTS]
DECIMALS = [Decimal(text) for text in TEXTS]
DOCUMENT = json.dumps([{"price": price} for price in FLOATS])


def format_cents(cents: int) -> str:
    """Write -150 as -1.50. `-150 // 100` alone would be -2."""
    units, rest = divmod(abs(cents), 100)
    return f"{'-' if cents < 0 else ''}{units:,}.{rest:02}"


def parse_cents(text: str) -> int:
    units, _, rest = text.partition(".")
    if len(rest) != 2:  # Otherwise "1.5" would be 15 cents.
        raise ValueError(f"not an amount with two decimals: {text!r}")
    return int(units + rest)


assert [format_cents(cents) for cents in (-150, -5, 0, 123_456)] == [
    "-1.50",
    "-0.05",
    "0.00",
    "1,234.56",
]
assert [parse_cents(text) for text in ("-1.50", "-0.05", "0.00")] == [-150, -5, 0]


def total_decimal() -> str:
    total = Decimal(0)
    for price, quantity in zip(DECIMALS, QUANTITIES, strict=True):
        total += price * quantity
    return f"{total:,.2f}"


def total_cents() -> str:
    total = 0
    for price, quantity in zip(CENTS, QUANTITIES, strict=True):
        total += price * quantity
    return format_cents(total)


def sumprod_cents() -> str:
    """For integers, `sumprod` returns an integer, which its type hint doesn't say."""
    return format_cents(math.sumprod(CENTS, QUANTITIES))  # ty: ignore[invalid-argument-type]


def sumprod_decimal() -> str:
    return f"{math.sumprod(DECIMALS, QUANTITIES):,.2f}"  # ty: ignore[invalid-argument-type]


def total_float() -> str:
    total = 0.0
    for price, quantity in zip(FLOATS, QUANTITIES, strict=True):
        total += price * quantity
    return f"{total:,.2f}"


def read_and_total_decimal() -> str:
    total = Decimal(0)
    for text, quantity in zip(TEXTS, QUANTITIES, strict=True):
        total += Decimal(text) * quantity
    return f"{total:,.2f}"


def read_and_total_cents() -> str:
    total = 0
    for text, quantity in zip(TEXTS, QUANTITIES, strict=True):
        total += round(float(text) * 100) * quantity
    return format_cents(total)


CASES = {
    "read, multiply, add, write the total": {
        "Decimal": read_and_total_decimal,
        "integer cents": read_and_total_cents,
    },
    "multiply and add": {
        "Decimal": total_decimal,
        "integer cents": total_cents,
        "math.sumprod(cents, quantities)": sumprod_cents,
        "math.sumprod(Decimals, quantities)": sumprod_decimal,
        "float, rounded at the end": total_float,
    },
    "read a price": {
        "Decimal(text)": lambda: len([Decimal(text) for text in TEXTS]),
        "text to integer cents": lambda: len([parse_cents(text) for text in TEXTS]),
        "round(float(text) * 100)": lambda: len([round(float(text) * 100) for text in TEXTS]),
    },
    "write a price": {
        'f"{price:,.2f}", Decimal': lambda: len([f"{price:,.2f}" for price in DECIMALS]),
        "integer cents": lambda: len([format_cents(cents) for cents in CENTS]),
    },
    "prices in JSON": {
        "json.loads(text, parse_float=Decimal)": lambda: len(
            json.loads(DOCUMENT, parse_float=Decimal)
        ),
        "json.loads(text), then round to cents": lambda: len(
            [round(row["price"] * 100) for row in json.loads(DOCUMENT)]
        ),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

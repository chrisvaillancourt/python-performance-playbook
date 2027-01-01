"""Ask what kind of object each of 1,000 values is, and call the right code for it."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import singledispatch
from typing import Protocol, runtime_checkable


@runtime_checkable
class Priced(Protocol):
    price: float
    quantity: int

    def total(self) -> float: ...


@runtime_checkable
class HasTotal(Protocol):
    def total(self) -> float: ...


@dataclass
class Product:
    price: float
    quantity: int

    def total(self) -> float:
        return self.price * self.quantity

    def cost(self) -> float:
        return self.price


@dataclass(slots=True)
class SlotProduct:
    """With slots, `price` and `quantity` are part of the class, so the answer can be cached."""

    price: float
    quantity: int

    def total(self) -> float:
        return self.price * self.quantity


@dataclass
class Shipping:
    weight: float

    def cost(self) -> float:
        return self.weight


@dataclass
class Discount:
    percent: float

    def cost(self) -> float:
        return self.percent


PRODUCTS = [Product(i * 0.5, i % 5) for i in range(1000)]
MIXED = [(Product(i, 1), Shipping(i), Discount(i))[i % 3] for i in range(1000)]
SLOT_PRODUCTS = [SlotProduct(i * 0.5, i % 5) for i in range(1000)]
SHIPPINGS = [Shipping(i) for i in range(1000)]


def count(items: list, test: Callable[[object], bool]) -> Callable[[], int]:
    return lambda: sum([test(item) for item in items])


def has_members(item: object) -> bool:
    return hasattr(item, "price") and hasattr(item, "quantity") and hasattr(item, "total")


@singledispatch
def cost(item: object) -> float:
    raise TypeError(f"no cost for {item!r}")


@cost.register
def _(item: Product) -> float:
    return item.price


@cost.register
def _(item: Shipping) -> float:
    return item.weight


@cost.register
def _(item: Discount) -> float:
    return item.percent


def cost_by_isinstance(item: object) -> float:
    if isinstance(item, Product):
        return item.price
    if isinstance(item, Shipping):
        return item.weight
    if isinstance(item, Discount):
        return item.percent
    raise TypeError(f"no cost for {item!r}")


def cost_by_match(item: object) -> float:
    match item:
        case Product():
            return item.price
        case Shipping():
            return item.weight
        case Discount():
            return item.percent
    raise TypeError(f"no cost for {item!r}")


COSTS: dict[type, Callable[..., float]] = {
    Product: lambda item: item.price,
    Shipping: lambda item: item.weight,
    Discount: lambda item: item.percent,
}


def cost_by_dict(item: object) -> float:
    return COSTS[type(item)](item)


CASES = {
    "protocol with attributes, all match": {
        "isinstance(item, Priced)": count(PRODUCTS, lambda item: isinstance(item, Priced)),
        "isinstance(item, Product), the class": count(
            PRODUCTS, lambda item: isinstance(item, Product)
        ),
        "hasattr for each member": count(PRODUCTS, has_members),
    },
    "protocol with attributes, none match": {
        "isinstance(item, Priced)": count(SHIPPINGS, lambda item: isinstance(item, Priced)),
        "isinstance(item, Product), the class": count(
            SHIPPINGS, lambda item: isinstance(item, Product)
        ),
    },
    "protocol with attributes, class with slots": {
        "isinstance(item, Priced)": count(SLOT_PRODUCTS, lambda item: isinstance(item, Priced)),
        "isinstance(item, SlotProduct), the class": count(
            SLOT_PRODUCTS, lambda item: isinstance(item, SlotProduct)
        ),
    },
    "protocol with only methods, all match": {
        "isinstance(item, HasTotal)": count(PRODUCTS, lambda item: isinstance(item, HasTotal)),
        "isinstance(item, Product), the class": count(
            PRODUCTS, lambda item: isinstance(item, Product)
        ),
    },
    "protocol with only methods, none match": {
        "isinstance(item, HasTotal)": count(SHIPPINGS, lambda item: isinstance(item, HasTotal)),
        "isinstance(item, Product), the class": count(
            SHIPPINGS, lambda item: isinstance(item, Product)
        ),
        'hasattr(item, "total")': count(SHIPPINGS, lambda item: hasattr(item, "total")),
    },
    "three types, one function each": {
        "singledispatch": lambda: sum([cost(item) for item in MIXED]),
        "if isinstance(...)": lambda: sum([cost_by_isinstance(item) for item in MIXED]),
        "match item: case Product()": lambda: sum([cost_by_match(item) for item in MIXED]),
        "dict of functions by type(item)": lambda: sum([cost_by_dict(item) for item in MIXED]),
        "item.cost(), a method of each class": lambda: sum([item.cost() for item in MIXED]),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

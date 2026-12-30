"""Turn 1,000 dataclass instances into dicts, flat ones and ones that hold a list of others."""

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class Item:
    sku: str
    quantity: int
    price: float


@dataclass
class Order:
    number: int
    customer: str
    items: list[Item]


ITEMS = [Item(f"SKU-{i}", i % 5, i * 0.5) for i in range(1000)]
ORDERS = [Order(i, f"user {i}", ITEMS[i : i + 3]) for i in range(1000)]
NAMES = [field.name for field in dataclasses.fields(Item)]


def item_to_dict(item: Item) -> dict:
    return {"sku": item.sku, "quantity": item.quantity, "price": item.price}


def order_to_dict(order: Order) -> dict:
    items = [item_to_dict(item) for item in order.items]
    return {"number": order.number, "customer": order.customer, "items": items}


def convert(records: list, function: Callable) -> Callable[[], list[dict]]:
    return lambda: [function(record) for record in records]


CASES = {
    "flat records": {
        "dataclasses.asdict(item)": convert(ITEMS, dataclasses.asdict),
        "a dict display": convert(ITEMS, item_to_dict),
        "vars(item).copy()": convert(ITEMS, lambda item: vars(item).copy()),
        "getattr for each field name": convert(
            ITEMS, lambda item: {name: getattr(item, name) for name in NAMES}
        ),
    },
    "records with a list of others": {
        "dataclasses.asdict(order)": convert(ORDERS, dataclasses.asdict),
        "a function for each class": convert(ORDERS, order_to_dict),
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

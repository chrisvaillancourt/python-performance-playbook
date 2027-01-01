"""Call a method 1,000 times, looking it up each time or once before the loop."""

ITEMS = range(1000)
WORDS = [f"word{i % 50}" for i in ITEMS]
LENGTHS = {f"word{i}": i for i in range(40)}


class Scale:
    def __init__(self, factor: int) -> None:
        self.factor = factor

    def apply(self, value: int) -> int:
        return value * self.factor


def append() -> list[int]:
    out = []
    for item in ITEMS:
        out.append(item * 2)
    return out


def append_hoisted() -> list[int]:
    out = []
    append = out.append
    for item in ITEMS:
        append(item * 2)
    return out


def add() -> set[str]:
    seen = set()
    for word in WORDS:
        seen.add(word)
    return seen


def add_hoisted() -> set[str]:
    seen = set()
    add = seen.add
    for word in WORDS:
        add(word)
    return seen


def get() -> int:
    lengths = LENGTHS
    total = 0
    for word in WORDS:
        total += lengths.get(word, 0)
    return total


def get_hoisted() -> int:
    get = LENGTHS.get
    total = 0
    for word in WORDS:
        total += get(word, 0)
    return total


def python_method() -> int:
    scale = Scale(3)
    total = 0
    for item in ITEMS:
        total += scale.apply(item)
    return total


def python_method_hoisted() -> int:
    apply = Scale(3).apply
    total = 0
    for item in ITEMS:
        total += apply(item)
    return total


CASES = {
    "list.append": {"out.append(x)": append, "append = out.append": append_hoisted},
    "set.add": {"seen.add(x)": add, "add = seen.add": add_hoisted},
    "dict.get": {"lengths.get(x, 0)": get, "get = lengths.get": get_hoisted},
    "a method written in Python": {
        "scale.apply(x)": python_method,
        "apply = scale.apply": python_method_hoisted,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})

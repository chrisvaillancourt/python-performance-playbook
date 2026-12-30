"""The loops to speed up, in plain annotated Python. Cython and mypyc also compile this file."""


def edit_distance(a: str, b: str) -> int:
    """Count the insertions, deletions and replacements that turn `a` into `b`."""
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def largest_drop(prices: list[float]) -> float:
    """Return the largest fall from a peak to any later price."""
    peak = prices[0]
    drop = 0.0
    for price in prices:
        if price > peak:
            peak = price
        elif peak - price > drop:
            drop = peak - price
    return drop


def clamp(value: int, low: int, high: int) -> int:
    """Too little work to be worth a trip into compiled code, which is the point."""
    if value < low:
        return low
    if value > high:
        return high
    return value

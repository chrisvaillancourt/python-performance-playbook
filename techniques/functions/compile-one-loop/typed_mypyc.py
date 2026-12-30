"""The edit distance with mypyc's native integers and explicit indexes. It is still valid Python."""

from mypy_extensions import i64


def edit_distance(a: str, b: str) -> int:
    width: i64 = len(b)
    row: list[int] = list(range(len(b) + 1))
    for i in range(len(a)):
        x = a[i]
        diagonal: i64 = row[0]
        left: i64 = i + 1
        row[0] = i + 1
        j: i64 = 0
        while j < width:
            above: i64 = row[j + 1]
            best: i64 = diagonal if x == b[j] else diagonal + 1
            if above + 1 < best:
                best = above + 1
            if left + 1 < best:
                best = left + 1
            row[j + 1] = best
            diagonal = above
            left = best
            j += 1
    return row[width]

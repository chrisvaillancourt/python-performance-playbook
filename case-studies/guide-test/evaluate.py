"""Compare the two groups as the plan in README.md says.

python evaluate.py FOLDER TIMES.json [INVALID ...]

Counts the pairs in which the program made with the guide is the faster one, and prints the ratio
of the geometric means. Runs named as INVALID rank below all others.
"""

import json
import math
import statistics
import sys
from math import comb
from pathlib import Path


def ways(a: int, b: int, pairs: int, memo: dict[tuple[int, int, int], int]) -> int:
    """Count the orders of two groups in which the first one wins this many pairs."""
    if pairs < 0:
        return 0
    if a == 0 or b == 0:
        return int(pairs == 0)
    key = (a, b, pairs)
    if key not in memo:
        memo[key] = ways(a - 1, b, pairs - b, memo) + ways(a, b - 1, pairs, memo)
    return memo[key]


def chance(size: int, programs: int, wins: float) -> float:
    """Return how often a result at least this clear happens if the guide does nothing."""
    memo: dict[tuple[int, int, int], int] = {}
    one = [ways(size, size, n, memo) / comb(2 * size, size) for n in range(size * size + 1)]
    total = [1.0]
    for _ in range(programs):
        longer = [0.0] * (len(total) + size * size)
        for i, p in enumerate(total):
            for j, q in enumerate(one):
                longer[i + j] += p * q
        total = longer
    wins = max(wins, len(total) - 1 - wins)
    return min(1.0, 2 * sum(total[math.ceil(wins) :]))


def main() -> None:
    root = Path(sys.argv[1])
    key = json.loads((root / "key.json").read_text("utf-8"))
    times = json.loads(Path(sys.argv[2]).read_text("utf-8"))
    invalid = set(sys.argv[3:])
    all_wins = 0.0
    for program in ("search", "warehouse"):
        groups = {
            guide: [
                n for n, run in key.items() if run["program"] == program and run["guide"] == guide
            ]
            for guide in (True, False)
        }
        rank = {n: math.inf if n in invalid else times[n]["median"] for n in key}
        wins = 0.0
        for a in groups[True]:
            for b in groups[False]:
                wins += 0.5 if rank[a] == rank[b] else float(rank[a] < rank[b])
        all_wins += wins
        original = statistics.mean([times[f"original {n}, {program}"]["median"] for n in (1, 2)])
        means = {}
        for guide, names in groups.items():
            valid = [times[n]["median"] for n in names if n not in invalid]
            means[guide] = statistics.geometric_mean(valid)
            shown = ", ".join([f"{time:.3f}" for time in sorted(valid)])
            spread = statistics.stdev([math.log(time) for time in valid])
            print(f"{program}, {'with' if guide else 'without'} the guide: {shown} s")
            print(
                f"  geometric mean {means[guide]:.3f} s, spread {spread:.0%}, "
                f"{original / means[guide]:.2f}× as fast as the original"
            )
        ratio = means[False] / means[True]
        print(
            f"  with the guide {ratio:.2f}× as fast as without, {wins:g} of 25 pairs, "
            f"chance {chance(5, 1, wins):.3f}"
        )
    print(f"both: {all_wins:g} of 50 pairs, chance {chance(5, 2, all_wins):.3f}")


if __name__ == "__main__":
    main()

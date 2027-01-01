"""Replace `d[key]` by `d.get(key)` in the two hot functions of betweenness centrality.

for jit in 0 1; do
    PYTHON_JIT=$jit uv run --no-project -p 3.15+gil --with networkx==3.7 networkx_get.py
done
"""

import inspect
import statistics
import sys
import time

import networkx
from networkx.algorithms.centrality import betweenness

GRAPH = networkx.gnm_random_graph(60, 200, seed=1)
# Only reads. What is stored with d[key] = value stays as it is.
REPLACEMENTS = {
    "Dv = D[v]": "Dv = D.get(v)",
    "sigmav = sigma[v]": "sigmav = sigma.get(v)",
    "if D[w] ==": "if D.get(w) ==",
    "P[w].append": "P.get(w).append",
    "(1 + delta[w]) / sigma[w]": "(1 + delta.get(w)) / sigma.get(w)",
    "in P[w]:": "in P.get(w):",
    "+= sigma[v] * coeff": "+= sigma.get(v) * coeff",
    "+= delta[w]": "+= delta.get(w)",
}


def with_get() -> dict:
    functions = (betweenness._single_source_shortest_path_basic, betweenness._accumulate_basic)
    source = "".join([inspect.getsource(function) for function in functions])
    for old, new in REPLACEMENTS.items():
        assert old in source, f"this version of networkx has no {old!r}"
        source = source.replace(old, new)
    names = dict(vars(betweenness))
    exec(source, names)
    return names


def centrality(names: dict) -> float:
    scores = dict.fromkeys(GRAPH, 0.0)
    for node in GRAPH:
        order, before, paths, _ = names["_single_source_shortest_path_basic"](GRAPH, node)
        scores, _ = names["_accumulate_basic"](scores, order, before, paths, node)
    return round(sum(scores.values()), 6)


if __name__ == "__main__":
    for name, names in (("d[key]", vars(betweenness)), ("d.get(key)", with_get())):
        end = time.perf_counter() + 2
        while time.perf_counter() < end:
            centrality(names)
        times = []
        for _ in range(200):
            start = time.perf_counter()
            result = centrality(names)
            times.append(time.perf_counter() - start)
        build = "JIT" if sys._jit.is_enabled() else "default"
        print(f"{build:8} {name:11} {statistics.median(times) * 1e3:.2f} ms, result {result}")

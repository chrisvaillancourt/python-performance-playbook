Fri Jan  1 06:22:32 UTC 2027
Times are the median of 10-20 runs of the whole command including `uv run`; `python -c pass` alone takes 20 ms.
1. Rewrite: 4 forked processes, lookup table from whitespace-separated chunks to terms, JSON scanner without the json module, no re/dataclasses/typing/pathlib, top 5 rounded only, scores per term cached, excerpts only for the winners: 2025 -> 217 ms, kept.

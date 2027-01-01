Fri Jan  1 06:22:38 UTC 2027

Times are medians of 30 runs of the whole program on data/, started with Python directly (without `uv run`).

- Rewrote the program: one forked process per CPU indexes and searches its share of the documents; terms are remembered per chunk between spaces instead of using a regular expression; titles and texts are cleaned only when shown; `re`, `json`, `dataclasses` aren't imported. 1671 ms -> 143 ms. Kept.
- Python options `-I -S` (RUN.txt), which skip the import of `site`. 143 ms -> 141 ms. Kept.

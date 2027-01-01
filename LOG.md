Fri Jan  1 06:22:38 UTC 2027

Times are medians of 30 runs of the whole program on data/, started with Python directly (without `uv run`).

- Rewrote the program: one forked process per CPU indexes and searches its share of the documents; terms are remembered per chunk between spaces instead of using a regular expression; titles and texts are cleaned only when shown; `re`, `json`, `dataclasses` aren't imported. 1671 ms -> 143 ms. Kept.
- Python options `-I -S` (RUN.txt), which skip the import of `site`. 143 ms -> 141 ms. Kept.
- Authors are folded once instead of for each query, queries are read after the documents (their words are known by then), split texts are kept for the excerpts, a shortcut for a word with one punctuation mark behind it. 141 ms -> 120 ms. Kept.
- Lines that can't hold an object are recognised by their first and last character, as an error of the JSON scanner imports `json`. 120 ms -> 115 ms. Kept.
- `PYTHON_JIT=1`, `PYTHON_PYMALLOC_HUGEPAGES=1`: no difference. `PYTHONMALLOC=malloc`: 141 ms -> 160 ms. Not kept.

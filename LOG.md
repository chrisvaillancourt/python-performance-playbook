Fri Jan  1 06:22:38 UTC 2027

Times are medians of 30 runs of the whole program on data/, started with Python directly (without `uv run`).

- Rewrote the program: one forked process per CPU indexes and searches its share of the documents; terms are remembered per chunk between spaces instead of using a regular expression; titles and texts are cleaned only when shown; `re`, `json`, `dataclasses` aren't imported. 1671 ms -> 143 ms. Kept.
- Python options `-I -S` (RUN.txt), which skip the import of `site`. 143 ms -> 141 ms. Kept.
- Authors are folded once instead of for each query, queries are read after the documents (their words are known by then), split texts are kept for the excerpts, a shortcut for a word with one punctuation mark behind it. 141 ms -> 120 ms. Kept.
- Lines that can't hold an object are recognised by their first and last character, as an error of the JSON scanner imports `json`. 120 ms -> 115 ms. Kept.
- `PYTHON_JIT=1`, `PYTHON_PYMALLOC_HUGEPAGES=1`: no difference. `PYTHONMALLOC=malloc`: 141 ms -> 160 ms. Not kept.
- Texts are no longer counted one by one: each chunk leads to a list shared by its term, to which the document's number is appended (in C). Frequencies are counted only for searched terms. The common terms per year are counted only for the most frequent terms, with a check that the others can't matter. 115 ms -> 112 ms. Kept. (First try with the same bound for titles and texts: 150 ms, as the check failed for all years.)
- The terms of all different chunks are found in bulk after reading the texts, with `lower` and `rstrip` on all of them. 112 ms -> 112 ms, but the stage became shorter on its own. Kept.
- The cutoff for the best five comes from the scores of the rarest term instead of from sorting all scores. 112 ms -> 111 ms. Kept. (Working it out for every term beforehand: 115 ms, not kept.)
- `posix` instead of `os`, which needn't be imported then, and terms sent as one string. 111 ms -> 110 ms. Kept.
- Leaving out documents that contain only terms with low scores (as in MaxScore). 111 ms -> 120 ms, as most queries have several terms of similar weight. Not kept.
- Filters compare dates as numbers; the larger one of the first two terms is copied; the search for an excerpt ends at a window with all matches. 111 ms -> 110 ms. Kept.
- Leaving the occurrences of a term in one list per chunk instead of joining them. 111 ms -> 113 ms. Not kept.
- Options `-X no_debug_ranges` and `-OO`: no difference. Not kept.
- Merging the best matches skips queries without a match in the own share, and `from __future__ import annotations`, as 5 ms of the time are compiling program.py. 110 ms -> 110 ms (the import alone 109.8 -> 109.2 ms). Kept.
- `PYTHON_PYMALLOC_HUGEPAGES=1`, `PYTHON_JIT=1`, `PYTHON_TLBC=0` again: within 1 ms. Not kept. Not keeping the split texts for the excerpts: 110 ms -> 112 ms. Not kept.
- LEADERS: 230 -> 145 ms, because everything has to be counted for most years. 260 -> 111 ms here, but with other seeds of make_data.py some years fail the check. 330 -> 112 to 114 ms with a wide margin on six inputs. Kept 330.

Final: 1671 ms -> 114 ms. The output was the same as the original's for data/, for 8 other collections of make_data.py and for 225 random messy ones.

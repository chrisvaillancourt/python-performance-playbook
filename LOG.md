Fri Jan  1 06:22:41 UTC 2027

All times are medians of 15 runs of the whole command in ms, `uv run` included (an empty Python script takes 20).

- Original program: 1780.
- Rewrote the program around three ideas: split texts at spaces and look up the term of each token in a dict, so that the slow folding and stemming runs once per token; fork 4 processes that index, search and count their own documents and exchange only totals and the best results; avoid imports (json, re, collections, dataclasses, typing, pathlib), garbage collection and the final cleanup. 1780 -> 147, kept.
- Environment variables and options: PYTHON_JIT=1, PYTHONMALLOC=malloc (much slower), PYTHON_PYMALLOC_HUGEPAGES=1, `-I -S`. Measured during a noisy minute, no clear gain at that time, not kept (see below for a second look at `-I -S`).
- Search visiting the terms of a query from the rarest on, and stopping when the others can't matter; documents sorted by date and id, so that date filters are ranges; tokens dropped after their terms are known. 147 -> 149, no gain in the search by itself, kept the last two.
- Search trying the 24 to 160 best documents of each term first: the search took 33 to 44 ms in a process instead of 20, dropped.
- Search with one large integer per term that has 16 bits for each document, so that approximate scores of all documents are added at once and only a few are scored exactly. Terms: stop words are in the table from the start, endings are chosen by the last letter. 147 -> 134, kept.

Fri Jan  1 06:22:41 UTC 2027

All times are medians of 15 runs of the whole command in ms, `uv run` included (an empty Python script takes 20).

- Original program: 1780.
- Rewrote the program around three ideas: split texts at spaces and look up the term of each token in a dict, so that the slow folding and stemming runs once per token; fork 4 processes that index, search and count their own documents and exchange only totals and the best results; avoid imports (json, re, collections, dataclasses, typing, pathlib), garbage collection and the final cleanup. 1780 -> 147, kept.
- Environment variables and options: PYTHON_JIT=1, PYTHONMALLOC=malloc (much slower), PYTHON_PYMALLOC_HUGEPAGES=1, `-I -S`. Measured during a noisy minute, no clear gain at that time, not kept (see below for a second look at `-I -S`).
- Search visiting the terms of a query from the rarest on, and stopping when the others can't matter; documents sorted by date and id, so that date filters are ranges; tokens dropped after their terms are known. 147 -> 149, no gain in the search by itself, kept the last two.
- Search trying the 24 to 160 best documents of each term first: the search took 33 to 44 ms in a process instead of 20, dropped.
- Search with one large integer per term that has 16 bits for each document, so that approximate scores of all documents are added at once and only a few are scored exactly. Terms: stop words are in the table from the start, endings are chosen by the last letter. 147 -> 134, kept.
(From here on the machine had become about 1.25 times slower and noisy. Versions took turns, and the times are first quartiles of 11 to 21 runs each.)

- Excerpts use the terms known from indexing and split the text only up to the end of the window; the best are found without making lists of all matches. In one process the search fell from 18 to 12 ms and the excerpts from 12 to 8. Whole program 188 -> 173 (medians), kept.
- Main process counts the different terms while the others search, and gets a smaller share (0.85) of the documents. 171 -> 171, within noise, but the last step got about 3 ms shorter, kept.
- `-I -S` (no site module; an empty script takes 17 instead of 20 ms in quiet minutes), simpler merging of results. 157 -> 156, kept.
- glibc MALLOC_TOP_PAD_ and MALLOC_MMAP_THRESHOLD_, PYTHON_PYMALLOC_HUGEPAGES=1: 171 -> 166 and 172, medians equal, not kept.

Fri Jan  1 06:22:41 UTC 2027

All times are medians of 15 runs of the whole command in ms, `uv run` included (an empty Python script takes 20).

- Original program: 1780.
- Rewrote the program around three ideas: split texts at spaces and look up the term of each token in a dict, so that the slow folding and stemming runs once per token; fork 4 processes that index, search and count their own documents and exchange only totals and the best results; avoid imports (json, re, collections, dataclasses, typing, pathlib), garbage collection and the final cleanup. 1780 -> 147, kept.

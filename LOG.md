Fri Jan  1 06:22:32 UTC 2027

Times are medians of `python program.py data/` in ms, without the 9 ms that `uv run` adds.

- Rewrote the program: 4 forked processes with a share of the documents each, a cache from token to term, postings only for query terms, top 5 before rounding, no import of re/json/collections/dataclasses. 2232 -> 190. Kept. (First version hung, because one read could swallow part of the next message.)

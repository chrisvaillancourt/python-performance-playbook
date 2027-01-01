Fri Jan  1 06:22:32 UTC 2027

Times are medians of `python program.py data/` in ms, without the 9 ms that `uv run` adds.

- Rewrote the program: 4 forked processes with a share of the documents each, a cache from token to term, postings only for query terms, top 5 before rounding, no import of re/json/collections/dataclasses. 2232 -> 190. Kept. (First version hung, because one read could swallow part of the next message.)
- Switched off the cyclic garbage collector, which went through the growing index again and again. 190 -> 184. Kept.
- Python options: `-I -S` 184 -> 178, kept for RUN.txt. The JIT on top of that (`-X jit=1` has no effect, PYTHON_JIT=1 -> 188) didn't help. Not kept.
- Removed common punctuation and capitals from a text before splitting it, to have fewer different tokens: 184 -> 193, str.replace costs more than it saves. Not kept.

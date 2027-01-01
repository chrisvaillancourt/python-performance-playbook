Fri Jan  1 06:22:40 UTC 2027

Times are medians of the whole program on data/ (15 runs or more, one at a time). Original: 2437 ms.

- Rewrote the program around one cached term per token (split at spaces, C-level map/Counter), per-term score dicts, top-5 selection without a full sort, plain classes instead of dataclasses, no pathlib/typing, GC off, and 4 forked processes that each index and search a part of the documents: 2437 -> 203 ms. Kept. (First try hung: helpers waited for a request after their last reply. They now serve a fixed number.)

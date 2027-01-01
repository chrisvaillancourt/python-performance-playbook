Fri Jan  1 06:22:40 UTC 2027

Times are medians of the whole program on data/ (15 runs or more, one at a time). Original: 2437 ms.

- Rewrote the program around one cached term per token (split at spaces, C-level map/Counter), per-term score dicts, top-5 selection without a full sort, plain classes instead of dataclasses, no pathlib/typing, GC off, and 4 forked processes that each index and search a part of the documents: 2437 -> 203 ms. Kept. (First try hung: helpers waited for a request after their last reply. They now serve a fixed number.)
- Kept the tokens of each text and their terms for the excerpts instead of splitting again, a shorter path for unknown tokens, merging score dicts with `|`: 203 -> 184 ms. Kept (the merge itself brought nothing).
- Merging scores by copying the larger dict and looping over the smaller one, finding matches for the excerpt with itertools.compress, one check for irregular tokens: 184 -> 174 ms. Kept.
- No regular expression for tokens of only letters in excerpts, heapq.nlargest instead of a full sort to find the 5th best score: 174 -> 167 ms. Kept.
- Kept no tokens after indexing a document; the excerpt splits the raw text again as far as needed: 167 -> 169 ms (noise). Kept, because it needs less memory.
- Shorter path for tokens that only differ by capital or punctuation from a known one, nlargest for the terms per year: 169 -> 170 ms (noise, first times 166). Kept.
- Share of the main process 0.19 -> 0.25, so that all processes finish indexing together (0.21: 166, 0.23: 163, 0.28: 168): 170 -> 161 ms. Kept.
- JIT (PYTHON_JIT=1): 167 ms where the default had 166-170. Not kept.
- PYTHON_PYMALLOC_HUGEPAGES=1: 160.4 against 161.9 ms in turns, and nothing together with -I -S. Not kept.
- Options -I -S (no site module): 161.9 -> 159.4 ms. Kept in RUN.txt.
- Merging the results of the parts without an extra tuple for each match: 158.9 -> 160.3 ms in turns (noise). Not kept.
- Postings as lists of document numbers instead of dicts: 158.9 -> 161.1 ms. Not kept.
- Replacing ". " and ", " by spaces before splitting, for fewer different tokens: measured alone, 13 ms for the replacing against 2 ms saved. Not built.
- Queries with an author score only the documents of this author: 159.6 -> 156.6 ms in turns. Kept.
- Skipping excerpt windows with fewer matches than the best has different terms: 156.6 -> 156.4 ms (noise). Not kept.
- gc.disable() before the other imports: 155.0 -> 154.6 ms (noise); share of the main process 0.24: 155.9. Neither kept.
- Interned terms: 154.4 -> 156.5 ms, and filling the postings with zip and map on top: 157.2 ms. Neither kept.

Final, with uv run and the command in RUN.txt: final 168 ms, original 2426 ms. Output compared with the original on data/, four other generated collections and 16 random collections with odd input.

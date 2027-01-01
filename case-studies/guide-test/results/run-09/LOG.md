Fri Jan  1 06:22:32 UTC 2027

Times are medians of `python program.py data/` in ms, without the 9 ms that `uv run` adds.

- Rewrote the program: 4 forked processes with a share of the documents each, a cache from token to term, postings only for query terms, top 5 before rounding, no import of re/json/collections/dataclasses. 2232 -> 190. Kept. (First version hung, because one read could swallow part of the next message.)
- Switched off the cyclic garbage collector, which went through the growing index again and again. 190 -> 184. Kept.
- Python options: `-I -S` 184 -> 178, kept for RUN.txt. The JIT on top of that (`-X jit=1` has no effect, PYTHON_JIT=1 -> 188) didn't help. Not kept.
- Removed common punctuation and capitals from a text before splitting it, to have fewer different tokens: 184 -> 193, str.replace costs more than it saves. Not kept.
- Computed the weights in one pass over the documents instead of collecting postings first (measured together with the next one).
- Skipped common terms in the search once they couldn't change the best 5 any more: 182 -> 187. The words of a query are too equally rare. Not kept.
- Merged score dictionaries with `|` and corrected the overlap, and weights in one pass: 186 -> 183 in an alternating comparison, hardly more than the noise. Kept, the code is shorter.
- PYTHON_PYMALLOC_HUGEPAGES=1: 184 -> 183, noise. PYTHONMALLOC=malloc: 184 -> 196. Free-threaded 3.15t with the same processes: 184 -> 202. Not kept.
- Shorter paths for frequency 1, for endings (by last letter) and for missing dates: 179 -> 178. Kept.
- Added up scores in a list with one entry per document instead of a dictionary: 178 -> 193. Not kept.
- Recognized cut-off lines by their ends, because the scanner imports json and re (6 ms) to report an error: 178 -> 172. Kept.
- Didn't load re for the empty token of an empty title: 172 -> 166. Kept. Compared with the original on 160 small random inputs with unusual lines, characters and dates: no difference.
- Gave process 0 a smaller share, as it has to put the results together: 2, 4 or 7 % less: 166 -> 168, 170, 174. Not kept.
- Sent the terms to process 0 before the search, so that it counts them while the others work: 166 -> 164. Kept.
- `-X no_debug_ranges` and `-OO`, to compile the program faster: 164 -> 165, 166. Not kept.
- Replaced empty lines in a text in one step instead of two: 159 -> 157. Kept. Another 120 random inputs without a difference.
- Looked up the rarity and the weights of a term together: 157 -> 157. Kept, as the code is shorter.

Final, with the command in RUN.txt and including `uv run`: 2287 -> 176 (medians of 9 alternating runs).

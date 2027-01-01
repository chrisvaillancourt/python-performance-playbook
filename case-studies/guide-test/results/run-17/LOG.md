Fri Jan  1 06:22:46 UTC 2027

Times are the minimum (median) of about 20 runs of `python program.py data/`, in ms, started from a small timing script without `uv run`.

- Original program: 2065 (2072).
- Rewrite: four forked processes that each index and search a share of the documents and exchange totals; terms cached per token; BM25 parts cached per term; only the best 5 matches ranked; few imports. Why: nearly all time went into per-word and per-posting Python work. 2065 -> 174. Kept.
- Interpreter options and variables: PYTHON_JIT=1, PYTHON_PYMALLOC_HUGEPAGES=1, PYTHONMALLOC=mimalloc: 174 -> 176, 178, 179. PYTHONMALLOC=malloc: 204. None kept. `-I -S` made no clear difference here; tried again later.
- Postings only for terms that queries use, entries per token kept for the excerpts, years merged from candidates instead of all counts, search stops when no other document can reach the best five. 174 -> 166. Kept.
- Split each text only once, cheaper path for new words, documents that can't reach the best five aren't scored, author filter as a set per folded name. 166 -> 144. Kept.
- Measured and left alone: operator.itemgetter instead of map for the token lookup (1.3 ms less in a microbenchmark, but harder to read), source without annotations (0.8 ms less to compile).

The machine became slower and noisier from here on, so versions were compared in alternating runs (before -> after, minimum).

- posix instead of os, top terms by document count from candidates only, one lookup less per posting: 147 -> 145, slower in a second comparison (154 -> 156). Not kept.
- Records as a stream instead of a list, excerpts split only as far as needed: 157 -> 158. Not kept.
- Bit masks instead of sets to count matches and apply filters: 150 -> 152. Not kept.
- `-I -S`, `-S`, `-I`, `-X no_debug_ranges`: no difference beyond the noise (145 to 149). Not kept, so there is no RUN.txt.
- Each process pinned to its own CPU: 156 -> 155, median worse. Fork only after the queries are parsed: 156 -> 157. Not kept.
- One cache for tokens and words instead of two, because a new word went through two slow paths: 174 -> 165. Kept.
- Final measurement in the slower state of the machine: original 2336 (2722), final 159 (191).

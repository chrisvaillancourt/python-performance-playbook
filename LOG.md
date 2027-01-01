Fri Jan  1 06:22:36 UTC 2027

Times are medians of the whole command from INSTRUCTIONS.md on data/, 30 runs each (the original 5). An empty program takes 17 ms.

1. Restructured everything: four forked processes that each index and search a quarter of the bytes, exchanging ids, term counts and best matches; memo of terms per space-separated chunk; per-term BM25 scores kept between queries; rounding only of possible winners; excerpts only for results that are shown; no dataclasses/pathlib/typing imports; no GC; exit without teardown: 1758 ms -> 200 ms, kept.
2. Excerpts reuse the terms from the index and search only the chunks they show; a sliding window finds the best one; the yearly top 5 is found by exchanging only terms that can be in it; chunks that are one word skip the regex: 200 ms -> 172 ms, kept.
3. Terms of the queries are known before indexing, so only their document counts are exchanged; top terms found like the yearly ones; endings looked up by last letter: 172 ms -> 173.7 ms, within noise, kept as the base for 4.
   PYTHON_JIT=1: 172.2 -> 173.8 ms; PYTHONMALLOC=mimalloc: -> 170.2 ms (noise); PYTHONMALLOC=malloc: -> 196.4 ms; PYTHON_PYMALLOC_HUGEPAGES=1: -> 172.4 ms; none used.
4. Matches counted with documents as bits of integers, and only documents scored that can reach the best five: 173.7 ms -> 170.1 ms, kept.
5. One memo for chunks instead of two for chunks and words, prepared bits, one exchange for all top terms: 170.1 ms -> 164.3 ms, kept. Options -I -S of Python: 163.7 -> 163.4 ms, no gain, not used.
6. Index each document right after parsing it, so that its text is split only once, and take the few repeated ones out again: 164.3 -> 165.6 ms, no gain alone; best-scored documents of the first term first, to get a high threshold early: no gain alone. Kept as the base for 7.
7. Excerpts take the terms per chunk from the index and split only the beginning of the text; the sorted scores are made only for the first term of a query: 165.0 ms -> 153.8 ms, kept.

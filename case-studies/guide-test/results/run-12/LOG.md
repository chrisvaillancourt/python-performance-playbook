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
8. Build the postings in a loop of their own after reading, which also makes removing repeated documents simple: 155.9 -> 154.8 ms, within noise, kept because it is simpler.
9. Test for a plain word before stripping punctuation, and fewer calls for ASCII words: 153.1 -> 153.0 ms, no gain, not kept.
10. Postings only for the terms of the queries, with a separate count of documents (timed alone): 7.3 ms -> 8.1 ms and more, not used.
11. Free-threaded build 3.15t with the same program: 153.4 -> 166.5 ms, not used. So there is no RUN.txt.
12. `search` itself takes the limit and is what the program calls: 154 -> 151.5 ms, within noise, kept because it replaces a second function.
13. Unbuffered reading and prepared bits for the authors: 155.5 -> 155.3 ms, no gain, not kept.

Final comparison: original 1742 ms (5 runs), final program 155 ms (40 runs).

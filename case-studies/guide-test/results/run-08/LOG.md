Fri Jan  1 06:22:32 UTC 2027
Times are the median of 10-20 runs of the whole command including `uv run`; `python -c pass` alone takes 20 ms.
1. Rewrite: 4 forked processes, lookup table from whitespace-separated chunks to terms, JSON scanner without the json module, no re/dataclasses/typing/pathlib, top 5 rounded only, scores per term cached, excerpts only for the winners: 2025 -> 217 ms, kept.
2. Postings only for terms of the queries, documents numbered in tie order (date filter = number range), two-step term lookup via the lower-case word, excerpt assembled from the whitespace chunks, only candidates for the top terms per year exchanged between processes: 217 -> 185 ms, kept.
3. Term lookup with itemgetter and filter(None), scores of a query merged with dict/set operators, length norms computed once, windows that can't win skipped: 185 -> 182 ms, kept.
4. Excerpts from the split text, lower bound for the top 5 from the documents with several terms, prefilled postings: 182 -> 172 ms, kept.
5. Text simplified with bytes.translate (lower case, punctuation to spaces) before splitting, so fewer different chunks; text on one line made only for excerpts; scores merged in place: 172 -> 178 ms at first, because excerpts became slower.
6. Terms of the index reused for excerpts and only the window split: 178 -> 168 ms, kept together with 5. Compared with the original on 60 random odd inputs as well: same output.
7. Options and environment (-S, -I -S, PYTHON_JIT=1, PYTHONMALLOC=mimalloc, PYTHON_PYMALLOC_HUGEPAGES=1): 174 -> 171-175 ms, within the noise, not kept (no RUN.txt).
8. Sets of documents as integer bit masks and a ranked list for each term, so that only documents with several terms are scored one by one: 172 -> 175 ms, not kept.
9. Excerpts cut from the raw text, with only their own whitespace put into order, and no search for empty terms in each text: 177 -> 168 ms, kept.
10. Endings looked up by last letter and a short way for words that are folded already: 167 -> 162 ms, kept.
11. bisect and operator replaced by their C modules, flat tuples for merging the best matches: 163 -> 161 ms, kept.
12. Options and environment again (-S -E, mimalloc, huge pages): 160 -> 160 ms, not kept.
13. First term of a query handled apart when merging scores: 157 -> 159 ms, not kept.
14. Postings filled in a plain loop over the frequencies instead of a set intersection: 161 -> 159 ms, kept.
15. Author filter applied before the scores are added up: 161 -> 158 ms, kept.
16. 3 or 5 processes instead of 4: 158 -> 187 and 193 ms, not kept.
17. Fix found with random inputs (division by zero if all documents consist of stop words) and long lines wrapped: 158 -> 158 ms, kept.

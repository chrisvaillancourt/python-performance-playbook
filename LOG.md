Fri Jan  1 06:22:24 UTC 2027
- Rewrite: one forked process per CPU on its own byte range of the documents, chunks (text.split()) looked up in a cache of terms instead of a regex, counting in C, BM25 parts per (term, document) calculated once, dict unions for the sums, private C modules in place of json/collections/re/dataclasses imports: 1793 ms before, see the next line for after; kept.
- Top 5 with upper bounds per term (skips documents that can't be among the best), match counts with bit sets, postings only for query terms, text kept uncut: 163 ms -> 154 ms, kept.

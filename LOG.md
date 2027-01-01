Fri Jan  1 06:22:24 UTC 2027
- Rewrite: one forked process per CPU on its own byte range of the documents, chunks (text.split()) looked up in a cache of terms instead of a regex, counting in C, BM25 parts per (term, document) calculated once, dict unions for the sums, private C modules in place of json/collections/re/dataclasses imports: 1793 ms before, see the next line for after; kept.
- Top 5 with upper bounds per term (skips documents that can't be among the best), match counts with bit sets, postings only for query terms, text kept uncut: 163 ms -> 154 ms, kept.
- Term tables for all terms instead of a separate count of documents, NFC per chunk instead of per text, faster window search: 145 ms -> 152 ms (noise), kept because it was needed for the next one.
- Keep the list of terms of each document for its excerpt, and cut only the part of the text that is shown: 152 ms -> 133 ms, kept.
- Pin each process to its own CPU: 133 ms -> 133 ms, not kept.
- PYTHON_JIT=1, PYTHON_PYMALLOC_HUGEPAGES=1: within the noise (149 -> 145 and 143 ms), not kept. PYTHONMALLOC=malloc: 167 ms, not kept.
- Short path for new ASCII words, sort only the different counts of a year: 133 ms -> 129 ms, kept.
- Option -S (no site module, which isn't used) in RUN.txt: 129 ms -> 125 ms, kept.
- Random input compared with the original showed that documents dated 0001-01-01 were mixed with undated ones, and that a crash could leave the other processes waiting: fixed, no change in time.

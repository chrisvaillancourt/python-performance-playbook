# search

`python program.py data/` indexes `data/documents/*.jsonl`, answers the queries in `data/queries.jsonl` and writes a report to standard output. Files are UTF-8 with one JSON object per line.

**Documents** have `id`, `title`, `author`, `date` and `text`. Files are read in the order of their names.
- Text is put into Unicode form NFC, and each run of whitespace becomes one space. Values that aren't strings count as empty, and dates that `date.fromisoformat` rejects as missing.
- Lines without a JSON object, an `id` or a `text` are counted as malformed. Empty lines are ignored. Of several documents with the same `id`, the first valid one counts.

**Terms.** Words are runs of letters and digits, with single apostrophes inside. Case, accents and the kind of apostrophe don't matter. Stop words are dropped. The first ending in `ENDINGS` that leaves at least 3 characters is replaced.

**Queries** have `id`, `text` and optional filters: `author` (case and accents don't matter), `from` and `to` (inclusive; documents without a date don't pass). Invalid dates in filters are ignored.
- A document matches if it has one of the terms and passes the filters. Repeated terms count once.
- The score is BM25, in which a title word counts as 3 occurrences, also in the length. Filters don't change the score.
- Scores are rounded to 6 decimals. Ties are ordered by date (newest first, no date last), then `id`. The best 5 are shown.

**Excerpts** have at most 24 words, without the punctuation at either end. For each matching word there is a window that begins 4 words before it, or earlier if it would otherwise go past the end of the text. The window with the most different query terms wins, then the one with the most matching words, then the first. `…` marks omitted text. Without a match in the text, the excerpt is its beginning, or `(no words)` if it has none.

**Statistics.** Lengths include title words 3 times, and the terms per year leave titles out. Authors are counted by exact spelling. Ties are in alphabetical order.

The tests use `fold`, `extract_terms`, `make_excerpt`, `parse_document`, `parse_query`, `read_records`, `build_index`, `search` and `Document`.

Fri Jan  1 06:22:36 UTC 2027

Times are medians of the whole command from INSTRUCTIONS.md on data/, 30 runs each (the original 5). An empty program takes 17 ms.

1. Restructured everything: four forked processes that each index and search a quarter of the bytes, exchanging ids, term counts and best matches; memo of terms per space-separated chunk; per-term BM25 scores kept between queries; rounding only of possible winners; excerpts only for results that are shown; no dataclasses/pathlib/typing imports; no GC; exit without teardown: 1758 ms -> 200 ms, kept.

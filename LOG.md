Fri Jan  1 06:22:47 UTC 2027
- Restructured the whole program: 4 forked processes with a share of the documents each, terms cached per token, no slow imports (re, json, dataclasses, pathlib), pruned search, windows from hit positions: 2750 ms -> 220 ms, kept
- Dates by bisection, authors folded once, tokens with a comma looked up without it: 220 -> 185 ms, kept
- Terms looked up by UTF-8 tokens that bytes.translate folded and cut (half as many different tokens), terms of a text kept for its excerpts, flat merge of results: 182 -> 164 ms, kept
